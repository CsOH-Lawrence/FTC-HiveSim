package com.pedropathing.revhub.drivetrains;

import com.pedropathing.algorithm.ForesightConfig;
import com.qualcomm.robotcore.hardware.DcMotorSimple;

import java.util.function.Consumer;

/** Pedro Pathing 3.x Mecanum 配置。 */
public class MecanumConfig {

    public final ForesightConfig.Property<String> frontLeftName = new ForesightConfig.Property<>("leftFront");
    public final ForesightConfig.Property<String> backLeftName = new ForesightConfig.Property<>("leftBack");
    public final ForesightConfig.Property<String> frontRightName = new ForesightConfig.Property<>("rightFront");
    public final ForesightConfig.Property<String> backRightName = new ForesightConfig.Property<>("rightBack");

    public final ForesightConfig.Property<DcMotorSimple.Direction> frontLeftDirection =
            new ForesightConfig.Property<>(DcMotorSimple.Direction.FORWARD);
    public final ForesightConfig.Property<DcMotorSimple.Direction> backLeftDirection =
            new ForesightConfig.Property<>(DcMotorSimple.Direction.FORWARD);
    public final ForesightConfig.Property<DcMotorSimple.Direction> frontRightDirection =
            new ForesightConfig.Property<>(DcMotorSimple.Direction.REVERSE);
    public final ForesightConfig.Property<DcMotorSimple.Direction> backRightDirection =
            new ForesightConfig.Property<>(DcMotorSimple.Direction.REVERSE);

    public MecanumConfig() {}

    public MecanumConfig(Consumer<MecanumConfig> configure) {
        if (configure != null) {
            configure.accept(this);
        }
    }
}
