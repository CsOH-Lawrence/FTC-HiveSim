package com.pedropathing.math;

/**
 * Pedro Pathing 3.x {@code Pose}（英寸 + 弧度）。
 */
public class Pose {

    private static final Pose ZERO = new Pose(0.0, 0.0, 0.0);

    private final double x;
    private final double y;
    private final double heading;

    public Pose(double x, double y, double heading) {
        this.x = x;
        this.y = y;
        this.heading = heading;
    }

    public static Pose zero() {
        return ZERO;
    }

    public double x() { return x; }
    public double y() { return y; }
    public double heading() { return heading; }

    public Pose plus(Pose other) {
        return new Pose(this.x + other.x, this.y + other.y, this.heading + other.heading);
    }

    public Pose minus(Pose other) {
        return new Pose(this.x - other.x, this.y - other.y, this.heading - other.heading);
    }

    public double distanceTo(Pose other) {
        return Math.hypot(this.x - other.x, this.y - other.y);
    }

    public Vector2D asVector() {
        return Vector2D.cartesian(x, y);
    }

    @Override
    public String toString() {
        return String.format("Pose(%.2f, %.2f, %.1f°)", x, y, Math.toDegrees(heading));
    }
}
