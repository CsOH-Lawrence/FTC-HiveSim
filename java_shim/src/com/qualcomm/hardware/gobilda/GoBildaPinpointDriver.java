package com.qualcomm.hardware.gobilda;

import com.qualcomm.robotcore.eventloop.opmode.OpMode;
import com.qualcomm.robotcore.hardware.HardwareMap;
import com.qualcomm.robotcore.hardware.MotorBus;

import org.firstinspires.ftc.robotcore.external.navigation.AngleUnit;
import org.firstinspires.ftc.robotcore.external.navigation.DistanceUnit;
import org.firstinspires.ftc.robotcore.external.navigation.Pose2D;
import org.firstinspires.ftc.robotcore.external.navigation.UnnormalizedAngleUnit;

import java.util.Map;

/**
 * goBILDA {@code GoBildaPinpointDriver} 的真实模拟实现（支持位姿 + 原始 X/Y 编码轮 ticks + 角速度）。
 *
 * <p>传感器槽来自 MuJoCo 世界系真值 {@code (x_m, y_m, yaw_rad)}。
 * 每次 {@link #update()} 会把世界系位移投影到机体系，按标称或 YAML 配置的
 * {@code ticks_per_inch / encoder_x_sign / encoder_y_sign / x_offset_in / y_offset_in}
 * 累加仿真编码轮 ticks，使 {@code SwappedPinpointLocalizer} 与官方 Pinpoint 读法都能精确闭环。
 */
public class GoBildaPinpointDriver {

    public enum DeviceStatus {
        NOT_READY, READY, CALIBRATING,
        FAULT_X_POD_NOT_DETECTED, FAULT_Y_POD_NOT_DETECTED,
        FAULT_NO_PODS_DETECTED, FAULT_IMU_RUNAWAY, FAULT_BAD_READ
    }

    public enum GoBildaOdometryPods {
        goBILDA_SWINGARM_POD,
        goBILDA_4_BAR_POD
    }

    public enum EncoderDirection {
        FORWARD,
        REVERSED
    }

    private static final double DEFAULT_TICKS_PER_INCH = 19.894 * 25.4;
    private static final double METERS_TO_INCHES = 1.0 / 0.0254;

    private final String name;
    private final int index;          // 3 槽：x(m), y(m), yaw(rad)

    // 起点系原点（世界系）
    private double originX = 0.0, originY = 0.0, originYaw = 0.0;
    private boolean originSet = false;

    // 仿真编码轮积分状态
    private boolean encPrimed = false;
    private double prevWorldX = 0.0, prevWorldY = 0.0, prevWorldYaw = 0.0;
    private double prevSimTime = 0.0;
    private double encXAccum = 0.0;
    private double encYAccum = 0.0;
    private double headingVelRadPerSec = 0.0;

    // 可由 YAML pinpoint 传感器项覆盖（默认正方向 + 4-Bar 标称）
    private double yamlXSign = 1.0;
    private double yamlYSign = 1.0;
    private double ticksPerInch = DEFAULT_TICKS_PER_INCH;
    private double podForwardLateralOffsetIn = 0.0;
    private double podStrafeForwardOffsetIn = 0.0;

    private double dirXSign = 1.0;
    private double dirYSign = 1.0;

    public GoBildaPinpointDriver(String name, int index) {
        this.name = name;
        this.index = index;
        String sim = HardwareMap.PORTS.get(name);
        Map<String, Double> params = sim != null ? HardwareMap.PINPOINT_PARAMS.get(sim) : null;
        if (params != null) {
            if (params.containsKey("encoder_x_sign")) yamlXSign = params.get("encoder_x_sign");
            if (params.containsKey("encoder_y_sign")) yamlYSign = params.get("encoder_y_sign");
            if (params.containsKey("ticks_per_inch") && params.get("ticks_per_inch") > 1.0) {
                ticksPerInch = params.get("ticks_per_inch");
            }
            if (params.containsKey("forward_pod_lateral_offset_in")) {
                podForwardLateralOffsetIn = params.get("forward_pod_lateral_offset_in");
            }
            if (params.containsKey("strafe_pod_forward_offset_in")) {
                podStrafeForwardOffsetIn = params.get("strafe_pod_forward_offset_in");
            }
        }
    }

    public void setEncoderResolution(GoBildaOdometryPods pods) {
        // 已按 4-Bar 或 YAML 标定值处理
    }

    public void setEncoderResolution(double ticksPerMm) {
        if (Double.isFinite(ticksPerMm) && ticksPerMm > 0.1) {
            this.ticksPerInch = ticksPerMm * 25.4;
        }
    }

    public void setEncoderDirections(EncoderDirection xDir, EncoderDirection yDir) {
        this.dirXSign = (xDir == EncoderDirection.REVERSED) ? -1.0 : 1.0;
        this.dirYSign = (yDir == EncoderDirection.REVERSED) ? -1.0 : 1.0;
    }

    public void setOffsets(double xOffset, double yOffset, DistanceUnit unit) {
        // 若 YAML 未显式指定物理轮偏置，保留默认 0
    }

    public void recalibrateIMU() {
        resetPosAndIMU();
    }

    /** 刷新缓存并推进仿真编码轮积分与角速度计算。 */
    public void update() {
        double wx = MotorBus.sensorValue(index);
        double wy = MotorBus.sensorValue(index + 1);
        double wyaw = MotorBus.sensorValue(index + 2);
        double simT = OpMode.simTimeFromShim();

        if (!originSet) {
            originX = wx;
            originY = wy;
            originYaw = wyaw;
            originSet = true;
        }
        if (!encPrimed) {
            prevWorldX = wx;
            prevWorldY = wy;
            prevWorldYaw = wyaw;
            prevSimTime = simT;
            encPrimed = true;
            headingVelRadPerSec = 0.0;
            return;
        }

        double dxW = (wx - prevWorldX) * METERS_TO_INCHES;
        double dyW = (wy - prevWorldY) * METERS_TO_INCHES;
        double dYaw = wrap(wyaw - prevWorldYaw);
        double midYaw = prevWorldYaw + 0.5 * dYaw;
        double c = Math.cos(midYaw), s = Math.sin(midYaw);
        double dBodyX = dxW * c + dyW * s;
        double dBodyY = -dxW * s + dyW * c;

        // 逆推两只编码轮应滚过的英寸数（与 SwappedPinpointLocalizer 严格互逆）
        double dPodForwardIn = dBodyX - podForwardLateralOffsetIn * dYaw;
        double dPodStrafeIn = dBodyY + podStrafeForwardOffsetIn * dYaw;

        encXAccum += yamlXSign * dirXSign * dPodForwardIn * ticksPerInch;
        encYAccum += yamlYSign * dirYSign * dPodStrafeIn * ticksPerInch;

        double dt = simT - prevSimTime;
        if (dt > 1e-5) {
            headingVelRadPerSec = dYaw / dt;
        }
        prevWorldX = wx;
        prevWorldY = wy;
        prevWorldYaw = wyaw;
        prevSimTime = simT;
    }

    public DeviceStatus getDeviceStatus() {
        return DeviceStatus.READY;
    }

    /** 归零：把当前世界位姿记为起点。 */
    public void resetPosAndIMU() {
        originX = MotorBus.sensorValue(index);
        originY = MotorBus.sensorValue(index + 1);
        originYaw = MotorBus.sensorValue(index + 2);
        originSet = true;
        prevWorldX = originX;
        prevWorldY = originY;
        prevWorldYaw = originYaw;
        prevSimTime = OpMode.simTimeFromShim();
        encPrimed = true;
        encXAccum = 0.0;
        encYAccum = 0.0;
        headingVelRadPerSec = 0.0;
    }

    public int getEncoderX() {
        return (int) Math.round(encXAccum);
    }

    public int getEncoderY() {
        return (int) Math.round(encYAccum);
    }

    public double getHeadingVelocity(UnnormalizedAngleUnit unit) {
        return unit != null ? unit.fromRadians(headingVelRadPerSec) : headingVelRadPerSec;
    }

    /** 世界位姿 → 起点系车体坐标（与真实 Pinpoint 的「robot centric」一致）。 */
    private double[] relativePose() {
        double x = MotorBus.sensorValue(index);
        double y = MotorBus.sensorValue(index + 1);
        double yaw = MotorBus.sensorValue(index + 2);
        if (!originSet) {
            resetPosAndIMU();
            return new double[] {0.0, 0.0, 0.0};
        }
        double dx = x - originX, dy = y - originY;
        double c = Math.cos(-originYaw), s = Math.sin(-originYaw);
        double rx = c * dx - s * dy;
        double ry = s * dx + c * dy;
        double ryaw = wrap(yaw - originYaw);
        return new double[] {rx, ry, ryaw};
    }

    private static double wrap(double a) {
        while (a > Math.PI) a -= 2 * Math.PI;
        while (a < -Math.PI) a += 2 * Math.PI;
        return a;
    }

    public Pose2D getPosition() {
        double[] p = relativePose();
        return new Pose2D(DistanceUnit.METER, p[0], p[1],
                AngleUnit.RADIANS, p[2]);
    }

    public double getPosX(DistanceUnit unit) {
        return unit.fromUnit(DistanceUnit.METER, relativePose()[0]);
    }

    public double getPosY(DistanceUnit unit) {
        return unit.fromUnit(DistanceUnit.METER, relativePose()[1]);
    }

    public double getHeading(AngleUnit unit) {
        return unit.fromUnit(AngleUnit.RADIANS, relativePose()[2]);
    }

    public String getDeviceName() {
        return name;
    }
}
