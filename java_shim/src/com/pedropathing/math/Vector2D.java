package com.pedropathing.math;

/** 二维向量（Pedro Pathing 3.x）。 */
public class Vector2D {

    private static final Vector2D ZERO = new Vector2D(0.0, 0.0);

    private final double x;
    private final double y;

    public Vector2D(double x, double y) {
        this.x = x;
        this.y = y;
    }

    public static Vector2D zero() { return ZERO; }

    public static Vector2D cartesian(double x, double y) {
        return new Vector2D(x, y);
    }

    public static Vector2D polar(double magnitude, double thetaRad) {
        return new Vector2D(magnitude * Math.cos(thetaRad), magnitude * Math.sin(thetaRad));
    }

    public double x() { return x; }
    public double y() { return y; }
    public double magnitude() { return Math.hypot(x, y); }
    public double theta() { return Math.atan2(y, x); }

    public Vector2D plus(Vector2D o) { return new Vector2D(x + o.x, y + o.y); }
    public Vector2D minus(Vector2D o) { return new Vector2D(x - o.x, y - o.y); }
    public Vector2D times(double s) { return new Vector2D(x * s, y * s); }

    public Vector2D rotate(double rad) {
        double c = Math.cos(rad), s = Math.sin(rad);
        return new Vector2D(x * c - y * s, x * s + y * c);
    }
}
