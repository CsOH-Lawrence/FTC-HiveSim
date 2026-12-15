package com.pedropathing.revhub.drivetrains;

import com.pedropathing.drivetrain.DrivePowers;
import com.pedropathing.drivetrain.Drivetrain;
import com.qualcomm.robotcore.hardware.DcMotor;
import com.qualcomm.robotcore.hardware.DcMotorEx;
import com.qualcomm.robotcore.hardware.HardwareMap;

import java.util.LinkedHashMap;
import java.util.Map;

/**
 * Pedro Pathing 3.x Mecanum 底盘的真实模拟驱动。
 *
 * <p>运动学与模拟器 {@code wheels_to_body([lf, rf, lb, rb])} 严格对偶：
 * <ul>
 *   <li>{@code forward > 0}：四轮同正 → 车头前进 (+X)</li>
 *   <li>{@code strafe > 0}：左前/右后负、右前/左后正 → 向左横移 (+Y)</li>
 *   <li>{@code turn > 0}：与真实 Daniel 车一致为顺时针；包一层
 *       {@code HeadingMatchedDrivetrain} 取反后，Foresight 正转向即逆时针 (+yaw)。</li>
 * </ul>
 */
public class Mecanum implements Drivetrain {

    private final DcMotorEx frontLeft;
    private final DcMotorEx backLeft;
    private final DcMotorEx frontRight;
    private final DcMotorEx backRight;

    private double lastForward = 0.0;
    private double lastStrafe = 0.0;
    private double lastTurn = 0.0;

    public Mecanum(HardwareMap hardwareMap, MecanumConfig config) {
        MecanumConfig cfg = config != null ? config : new MecanumConfig();
        frontLeft = hardwareMap.get(DcMotorEx.class, cfg.frontLeftName.get());
        backLeft = hardwareMap.get(DcMotorEx.class, cfg.backLeftName.get());
        frontRight = hardwareMap.get(DcMotorEx.class, cfg.frontRightName.get());
        backRight = hardwareMap.get(DcMotorEx.class, cfg.backRightName.get());

        frontLeft.setDirection(cfg.frontLeftDirection.get());
        backLeft.setDirection(cfg.backLeftDirection.get());
        frontRight.setDirection(cfg.frontRightDirection.get());
        backRight.setDirection(cfg.backRightDirection.get());

        setZeroPowerBehavior(DcMotor.ZeroPowerBehavior.BRAKE);
    }

    public void setZeroPowerBehavior(DcMotor.ZeroPowerBehavior behavior) {
        frontLeft.setZeroPowerBehavior(behavior);
        backLeft.setZeroPowerBehavior(behavior);
        frontRight.setZeroPowerBehavior(behavior);
        backRight.setZeroPowerBehavior(behavior);
    }

    @Override
    public void drive(DrivePowers powers, boolean voltageCompensation) {
        if (powers == null) {
            stop();
            return;
        }
        double f = sanitize(powers.forward());
        double s = sanitize(powers.strafe());
        double t = sanitize(powers.turn());
        lastForward = f;
        lastStrafe = s;
        lastTurn = t;

        double lf = f - s - t;
        double rf = f + s + t;
        double lb = f + s - t;
        double rb = f - s + t;

        double denom = Math.max(1.0,
                Math.max(Math.max(Math.abs(lf), Math.abs(rf)),
                         Math.max(Math.abs(lb), Math.abs(rb))));
        frontLeft.setPower(lf / denom);
        frontRight.setPower(rf / denom);
        backLeft.setPower(lb / denom);
        backRight.setPower(rb / denom);
    }

    @Override
    public double maxScaling(DrivePowers current, DrivePowers target) {
        return 1.0;
    }

    @Override
    public void stop() {
        stop(true);
    }

    @Override
    public void stop(boolean brake) {
        setZeroPowerBehavior(brake ? DcMotor.ZeroPowerBehavior.BRAKE : DcMotor.ZeroPowerBehavior.FLOAT);
        lastForward = 0.0;
        lastStrafe = 0.0;
        lastTurn = 0.0;
        frontLeft.setPower(0.0);
        frontRight.setPower(0.0);
        backLeft.setPower(0.0);
        backRight.setPower(0.0);
    }

    @Override
    public Map<String, Object> debug() {
        Map<String, Object> out = new LinkedHashMap<>();
        out.put("forward", lastForward);
        out.put("strafe", lastStrafe);
        out.put("turn", lastTurn);
        return out;
    }

    @Override
    public double interpolateVelocity(double current, double target, double dt) {
        return target;
    }

    private static double sanitize(double v) {
        if (!Double.isFinite(v)) return 0.0;
        return Math.max(-1.0, Math.min(1.0, v));
    }
}
