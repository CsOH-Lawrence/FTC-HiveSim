package com.pedropathing.drivetrain;

import java.util.Map;

/** Pedro Pathing 3.x 底盘驱动接口（对齐 HeadingMatchedDrivetrain 全部重写方法）。 */
public interface Drivetrain {

    void drive(DrivePowers powers, boolean voltageCompensation);

    double maxScaling(DrivePowers current, DrivePowers target);

    void stop();

    void stop(boolean brake);

    Map<String, Object> debug();

    double interpolateVelocity(double current, double target, double dt);
}
