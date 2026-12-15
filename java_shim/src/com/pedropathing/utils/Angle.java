package com.pedropathing.utils;

/** 弧度归一化与最短转向角工具（对齐 Pedro Pathing 3.x）。 */
public final class Angle {

    private static final double TWO_PI = 2.0 * Math.PI;

    private Angle() {}

    /** 归一化到 [0, 2π)。 */
    public static double normalize(double angle) {
        double a = angle % TWO_PI;
        if (a < 0.0) a += TWO_PI;
        return a;
    }

    /** 归一化到 [-π, π)。 */
    public static double normalizeSigned(double angle) {
        double a = (angle + Math.PI) % TWO_PI;
        if (a < 0.0) a += TWO_PI;
        return a - Math.PI;
    }

    /** 两角之间最短无符号差值 [0, π]。 */
    public static double smallestDifference(double a, double b) {
        return Math.abs(normalizeSigned(a - b));
    }

    /** 从 {@code from} 到 {@code to} 的最短转向符号（+1 逆时针，-1 顺时针）。 */
    public static double turnDirection(double from, double to) {
        return normalizeSigned(to - from) >= 0.0 ? 1.0 : -1.0;
    }
}
