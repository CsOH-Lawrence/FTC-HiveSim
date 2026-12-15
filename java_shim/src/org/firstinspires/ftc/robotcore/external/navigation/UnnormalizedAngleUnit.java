package org.firstinspires.ftc.robotcore.external.navigation;

/** FTC SDK 12 未归一化角度单位（供 Pinpoint getHeadingVelocity 等使用）。 */
public enum UnnormalizedAngleUnit {
    RADIANS,
    DEGREES;

    public double fromRadians(double rad) {
        return this == DEGREES ? Math.toDegrees(rad) : rad;
    }

    public double toRadians(double val) {
        return this == DEGREES ? Math.toRadians(val) : val;
    }
}
