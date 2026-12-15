package com.pedropathing.math;

/** 平面速度（in/s, in/s, rad/s）。 */
public class Velocity {

    private static final Velocity ZERO = new Velocity(0.0, 0.0, 0.0);

    private final double x;
    private final double y;
    private final double angular;

    public Velocity(double x, double y, double angular) {
        this.x = x;
        this.y = y;
        this.angular = angular;
    }

    public static Velocity zero() { return ZERO; }

    public double x() { return x; }
    public double y() { return y; }
    public double angular() { return angular; }
    public Vector2D linear() { return Vector2D.cartesian(x, y); }
}
