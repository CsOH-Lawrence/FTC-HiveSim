package org.firstinspires.ftc.teamcode;

import static com.pedropathing.api.Paths.line;

import com.pedropathing.algorithm.Foresight;
import com.pedropathing.algorithm.ForesightConfig;
import com.pedropathing.follower.Follower;
import com.pedropathing.localization.Localizer;
import com.pedropathing.localization.MotionState;
import com.pedropathing.math.Pose;
import com.pedropathing.math.Velocity;
import com.pedropathing.paths.Path;
import com.pedropathing.revhub.drivetrains.Mecanum;
import com.pedropathing.revhub.drivetrains.MecanumConfig;
import com.qualcomm.hardware.gobilda.GoBildaPinpointDriver;
import com.qualcomm.robotcore.eventloop.opmode.Autonomous;
import com.qualcomm.robotcore.eventloop.opmode.LinearOpMode;
import com.qualcomm.robotcore.hardware.DcMotor;
import com.qualcomm.robotcore.hardware.DcMotorSimple;

import org.firstinspires.ftc.robotcore.external.navigation.AngleUnit;
import org.firstinspires.ftc.robotcore.external.navigation.DistanceUnit;

/**
 * Pedro Pathing 3.x 闭环路径跟随示例（适配 {@code robot_config_A_pinpoint.yaml}）。
 *
 * <p>展示在模拟器中直接运行真实 Pedro {@code Follower + Foresight + Mecanum + Pinpoint}：
 * <ul>
 *   <li>第 1 段：沿直线开出起跑区并同步左转 90°（{@code line(...).linear(...)}）</li>
 *   <li>第 2 段：保持航向横移/推进到中区点位（{@code line(...).constant(...)}）</li>
 *   <li>第 3 段：短暂起转发射轮测试</li>
 * </ul>
 */
@Autonomous(name = "AutoPedroDemo")
public class AutoPedroDemo extends LinearOpMode {

    /** 轻量 Pinpoint → Pedro Localizer 桥接（英寸 + 弧度）。 */
    private static final class SimplePinpointLocalizer implements Localizer {
        private final GoBildaPinpointDriver pp;
        private Pose origin = Pose.zero();
        private Pose cur = Pose.zero();

        SimplePinpointLocalizer(GoBildaPinpointDriver pp) {
            this.pp = pp;
            this.pp.resetPosAndIMU();
        }

        @Override
        public void setPose(Pose setPose) {
            this.origin = setPose;
            this.pp.resetPosAndIMU();
            this.cur = setPose;
        }

        @Override
        public void update() {
            pp.update();
            double rx = pp.getPosX(DistanceUnit.INCH);
            double ry = pp.getPosY(DistanceUnit.INCH);
            double ryaw = pp.getHeading(AngleUnit.RADIANS);
            double c = Math.cos(origin.heading());
            double s = Math.sin(origin.heading());
            double gx = origin.x() + rx * c - ry * s;
            double gy = origin.y() + rx * s + ry * c;
            cur = new Pose(gx, gy, origin.heading() + ryaw);
        }

        @Override
        public MotionState state() {
            return MotionState.ofVelocity(cur, Velocity.zero());
        }

        @Override
        public void reset() {
            pp.resetPosAndIMU();
        }
    }

    @Override
    public void runOpMode() {
        GoBildaPinpointDriver pp = hardwareMap.get(GoBildaPinpointDriver.class, "pinpoint");
        DcMotor shooter = hardwareMap.get(DcMotor.class, "shooter");

        MecanumConfig mcfg = new MecanumConfig(c -> {
            c.frontLeftName.set("leftFront");
            c.backLeftName.set("leftBack");
            c.frontRightName.set("rightFront");
            c.backRightName.set("rightBack");
            c.frontLeftDirection.set(DcMotorSimple.Direction.FORWARD);
            c.backLeftDirection.set(DcMotorSimple.Direction.FORWARD);
            c.frontRightDirection.set(DcMotorSimple.Direction.REVERSE);
            c.backRightDirection.set(DcMotorSimple.Direction.REVERSE);
        });
        ForesightConfig fcfg = new ForesightConfig(c -> {
            c.maxAchievableForwardVelocity.set(80.0);
            c.maxVelocityConstraint.set(42.0);
        });

        Follower follower = new Follower(
            new SimplePinpointLocalizer(pp),
            new Mecanum(hardwareMap, mcfg),
            new Foresight(fcfg)
        );
        follower.holdEnd.set(false);
        follower.setPose(new Pose(0.0, 0.0, 0.0));

        waitForStart();

        // 第 1 段：向前开 18 in 同时左转 90°
        followTo(follower, line(follower.pose(), new Pose(18.0, 0.0, Math.toRadians(90.0)))
                .linear(0.0, Math.toRadians(90.0)));

        // 第 2 段：保持 +90° 朝向继续走 24 in
        followTo(follower, line(follower.pose(), new Pose(18.0, 24.0, Math.toRadians(90.0)))
                .constant(Math.toRadians(90.0)));

        // 结束打印 Pedro 闭环位姿
        Pose end = follower.pose();
        System.out.println("PEDRO_END=" + end);
        shooter.setPower(0.8);
        sleep(600);
        shooter.setPower(0.0);
    }

    private void followTo(Follower follower, Path path) {
        follower.follow(path);
        int guard = 0;
        while (opModeIsActive() && follower.isBusy() && guard < 1500) {
            follower.update();
            guard++;
        }
        follower.stop();
    }
}
