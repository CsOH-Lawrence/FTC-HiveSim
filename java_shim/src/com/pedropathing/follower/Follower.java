package com.pedropathing.follower;

import com.pedropathing.algorithm.Foresight;
import com.pedropathing.algorithm.ForesightConfig;
import com.pedropathing.drivetrain.DrivePowers;
import com.pedropathing.drivetrain.Drivetrain;
import com.pedropathing.localization.Localizer;
import com.pedropathing.math.Pose;
import com.pedropathing.math.Vector2D;
import com.pedropathing.paths.Path;
import com.pedropathing.revhub.drivetrains.Mecanum;
import com.pedropathing.utils.Angle;
import com.qualcomm.robotcore.eventloop.opmode.OpMode;

/**
 * Pedro Pathing 3.x {@code Follower} 真实闭环轨迹跟随实现（驱动 MuJoCo 底盘）。
 *
 * <p>每次 {@link #update()}：
 * <ol>
 *   <li>刷新 {@link Localizer} 位姿；</li>
 *   <li>按前瞻投影（lookahead）+ 机体系位姿误差 + {@link ForesightConfig#maxVelocityConstraint}
 *       计算平滑四轮功率并写入 {@link Drivetrain}；</li>
 *   <li>推进一个模拟步（{@link OpMode#stepActiveFromShim()}），使不调 {@code sleep()} 的
 *       {@code while (follower.isBusy()) follower.update();} 循环在模拟器里按真实周期前进。</li>
 * </ol>
 */
public class Follower {

    private static final double LOOKAHEAD_IN = 7.0;
    private static final double POS_TOL_IN = 1.6;
    private static final double HEADING_TOL_RAD = Math.toRadians(5.0);
    private static final double SLOWDOWN_DIST_IN = 12.0;

    public final ForesightConfig.Property<Boolean> holdEnd = new ForesightConfig.Property<>(false);

    private final Localizer localizer;
    private final Drivetrain drivetrain;
    private final Foresight foresight;

    private Pose pose = Pose.zero();
    private Path activePath = null;
    private Pose holdTarget = null;
    private double progressT = 0.0;
    private boolean busy = false;
    private boolean parametricEnd = true;

    /** 无参构造：兼容早期仅编桩测试。 */
    public Follower() {
        this(null, null, null);
    }

    public Follower(Localizer localizer, Drivetrain drivetrain, Foresight algorithm) {
        this.localizer = localizer;
        this.drivetrain = drivetrain;
        this.foresight = algorithm != null ? algorithm : new Foresight(new ForesightConfig());
        if (this.localizer != null) {
            this.pose = this.localizer.pose();
        }
    }

    public void setPose(Pose pose) {
        this.pose = pose != null ? pose : Pose.zero();
        if (localizer != null) {
            localizer.setPose(this.pose);
        }
    }

    public Pose pose() {
        return pose;
    }

    public void follow(Path path) {
        if (path == null) {
            stop();
            return;
        }
        this.activePath = path;
        this.holdTarget = null;
        this.progressT = 0.0;
        this.parametricEnd = false;
        this.busy = true;
    }

    public void hold(Pose target, boolean reset) {
        this.activePath = null;
        this.holdTarget = target != null ? target : pose;
        this.parametricEnd = false;
        this.busy = true;
    }

    public void stop() {
        this.activePath = null;
        this.holdTarget = null;
        this.busy = false;
        this.parametricEnd = true;
        if (drivetrain != null) {
            drivetrain.stop(true);
        }
    }

    public boolean isBusy() {
        return busy;
    }

    public boolean atParametricEnd() {
        return parametricEnd;
    }

    public double remainingDistance() {
        if (activePath != null) {
            return pose.distanceTo(activePath.endPose());
        }
        if (holdTarget != null) {
            return pose.distanceTo(holdTarget);
        }
        return 0.0;
    }

    public void update() {
        if (localizer != null) {
            localizer.update();
            this.pose = localizer.pose();
        }
        if (drivetrain == null) {
            return;
        }

        if (!busy) {
            OpMode.stepActiveFromShim();
            if (localizer != null) {
                localizer.update();
                this.pose = localizer.pose();
            }
            return;
        }

        double maxSpeedRatio = computeSpeedScale();
        if (activePath != null) {
            stepPath(maxSpeedRatio);
        } else if (holdTarget != null) {
            stepHold(maxSpeedRatio);
        } else {
            busy = false;
            drivetrain.stop(true);
        }

        OpMode.stepActiveFromShim();
        if (localizer != null) {
            localizer.update();
            this.pose = localizer.pose();
        }
    }

    private void stepPath(double maxSpeedRatio) {
        Pose end = activePath.endPose();
        double distEnd = pose.distanceTo(end);
        double pathLen = Math.max(0.1, activePath.length());

        progressT = activePath.closestT(pose.x(), pose.y(), progressT);
        double lookT = Math.min(1.0, progressT + LOOKAHEAD_IN / pathLen);
        Vector2D lookPt = activePath.pointAt(lookT);

        // 接近终点时直接瞄终点，保证末段收敛无偏移
        double targetX = distEnd <= LOOKAHEAD_IN ? end.x() : lookPt.x();
        double targetY = distEnd <= LOOKAHEAD_IN ? end.y() : lookPt.y();
        double targetHeading = activePath.headingAt(distEnd <= POS_TOL_IN * 1.5 ? 1.0 : lookT);

        double headingErr = Angle.normalizeSigned(targetHeading - pose.heading());
        boolean arrivedPos = distEnd <= POS_TOL_IN || (progressT >= 0.99 && distEnd <= POS_TOL_IN * 1.4);
        boolean arrivedHead = Math.abs(headingErr) <= HEADING_TOL_RAD;

        if (arrivedPos && arrivedHead) {
            parametricEnd = true;
            if (!Boolean.TRUE.equals(holdEnd.get())) {
                busy = false;
                activePath = null;
                drivetrain.stop(true);
                return;
            }
            // holdEnd=true：转入保持终点位姿
            holdTarget = new Pose(end.x(), end.y(), activePath.headingAt(1.0));
            activePath = null;
            stepHold(maxSpeedRatio);
            return;
        }

        driveToward(targetX, targetY, targetHeading, distEnd, maxSpeedRatio);
    }

    private void stepHold(double maxSpeedRatio) {
        double dist = pose.distanceTo(holdTarget);
        double headingErr = Angle.normalizeSigned(holdTarget.heading() - pose.heading());
        if (dist <= POS_TOL_IN && Math.abs(headingErr) <= HEADING_TOL_RAD) {
            parametricEnd = true;
            if (!Boolean.TRUE.equals(holdEnd.get())) {
                drivetrain.stop(true);
                return;
            }
        }
        driveToward(holdTarget.x(), holdTarget.y(), holdTarget.heading(), dist, maxSpeedRatio);
    }

    private void driveToward(double tx, double ty, double targetHeading,
                             double distToEnd, double maxSpeedRatio) {
        double ex = tx - pose.x();
        double ey = ty - pose.y();
        double c = Math.cos(pose.heading());
        double s = Math.sin(pose.heading());
        // 世界系误差 → 机体系（+X 车头前方，+Y 车体左侧）
        double bodyFwd = ex * c + ey * s;
        double bodyStrafe = -ex * s + ey * c;
        double headingErr = Angle.normalizeSigned(targetHeading - pose.heading());

        // 平滑比例控制 + 末段减速 + 克服静摩擦下限
        double kpTrans = 0.085;
        double fwdPow = bodyFwd * kpTrans;
        double strafePow = bodyStrafe * (kpTrans * 1.15);

        double transMag = Math.hypot(fwdPow, strafePow);
        double cap = maxSpeedRatio;
        if (distToEnd < SLOWDOWN_DIST_IN) {
            double ramp = Math.max(0.22, distToEnd / SLOWDOWN_DIST_IN);
            cap = Math.min(cap, ramp * maxSpeedRatio);
        }
        if (transMag > cap && transMag > 1e-6) {
            double scale = cap / transMag;
            fwdPow *= scale;
            strafePow *= scale;
        } else if (distToEnd > POS_TOL_IN && transMag > 1e-4 && transMag < 0.16) {
            double boost = 0.16 / transMag;
            fwdPow *= boost;
            strafePow *= boost;
        }

        double kpHeading = 1.15;
        double turnCcw = clamp(headingErr * kpHeading, -0.75, 0.75);
        if (Math.abs(headingErr) > HEADING_TOL_RAD && Math.abs(turnCcw) < 0.16) {
            turnCcw = Math.copySign(0.16, headingErr);
        }

        // HeadingMatchedDrivetrain 内部会取反 turn；若直接传未包装的 Mecanum，这里同步对齐 CCW 正向
        double driveTurn = (drivetrain instanceof Mecanum) ? -turnCcw : turnCcw;
        drivetrain.drive(new DrivePowers(fwdPow, strafePow, driveTurn), true);
    }

    private double computeSpeedScale() {
        double maxAch = 80.0;
        double limit = 80.0;
        if (foresight != null && foresight.config != null) {
            Double ach = foresight.config.maxAchievableForwardVelocity.get();
            Double lim = foresight.config.maxVelocityConstraint.get();
            if (ach != null && Double.isFinite(ach) && ach > 1.0) maxAch = ach;
            if (lim != null && Double.isFinite(lim) && lim > 1.0) limit = lim;
        }
        return clamp(limit / maxAch, 0.20, 0.92);
    }

    private static double clamp(double v, double lo, double hi) {
        return Math.max(lo, Math.min(hi, v));
    }
}
