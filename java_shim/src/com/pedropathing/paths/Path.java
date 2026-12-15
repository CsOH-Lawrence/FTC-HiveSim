package com.pedropathing.paths;

import com.pedropathing.math.Pose;
import com.pedropathing.math.Vector2D;
import com.pedropathing.utils.Angle;

/**
 * Pedro Pathing 3.x 路径（直线 / 二次贝塞尔曲线 + 航向插值）。
 *
 * <p>支持：
 * <ul>
 *   <li>{@link #constant(double)}：全程保持固定航向</li>
 *   <li>{@link #linear(double, double)} / {@link #linear(double, double, double)}：按进度线性插值航向</li>
 *   <li>{@link #linear(Pose, Pose)}：兼容早期 {@code Paths.line(a,b).linear(a,b)} 写法</li>
 *   <li>{@link #tangent()}：车头始终沿切线方向</li>
 * </ul>
 */
public class Path {

    public enum HeadingMode {
        CONSTANT,
        LINEAR,
        TANGENT
    }

    private final Pose start;
    private final Pose control;   // null 表示直线段
    private final Pose end;
    private final double approxLengthIn;

    private HeadingMode headingMode = HeadingMode.CONSTANT;
    private double startHeadingRad;
    private double endHeadingRad;
    private double headingEndT = 1.0;

    public Path() {
        this(Pose.zero(), null, Pose.zero());
    }

    public Path(Pose start, Pose end) {
        this(start, null, end);
    }

    public Path(Pose start, Pose control, Pose end) {
        this.start = start != null ? start : Pose.zero();
        this.control = control;
        this.end = end != null ? end : this.start;
        this.startHeadingRad = this.start.heading();
        this.endHeadingRad = this.end.heading();
        this.headingMode = HeadingMode.LINEAR;
        this.approxLengthIn = computeLength();
    }

    private double computeLength() {
        if (control == null) {
            return start.distanceTo(end);
        }
        double len = 0.0;
        Vector2D prev = pointAt(0.0);
        int steps = 24;
        for (int i = 1; i <= steps; i++) {
            Vector2D cur = pointAt((double) i / steps);
            len += cur.minus(prev).magnitude();
            prev = cur;
        }
        return len;
    }

    public Path constant(double headingRad) {
        this.headingMode = HeadingMode.CONSTANT;
        this.startHeadingRad = headingRad;
        this.endHeadingRad = headingRad;
        this.headingEndT = 1.0;
        return this;
    }

    public Path linear(double startHeadingRad, double endHeadingRad) {
        return linear(startHeadingRad, endHeadingRad, 1.0);
    }

    public Path linear(double startHeadingRad, double endHeadingRad, double endT) {
        this.headingMode = HeadingMode.LINEAR;
        this.startHeadingRad = startHeadingRad;
        this.endHeadingRad = endHeadingRad;
        this.headingEndT = Math.max(0.05, Math.min(1.0, endT));
        return this;
    }

    public Path linear(Pose a, Pose b) {
        double h0 = a != null ? a.heading() : start.heading();
        double h1 = b != null ? b.heading() : end.heading();
        return linear(h0, h1, 1.0);
    }

    public Path tangent() {
        this.headingMode = HeadingMode.TANGENT;
        return this;
    }

    public Path build() {
        return this;
    }

    public Pose startPose() { return start; }
    public Pose endPose() { return end; }
    public double length() { return approxLengthIn; }

    public Vector2D pointAt(double t) {
        double u = Math.max(0.0, Math.min(1.0, t));
        if (control == null) {
            return Vector2D.cartesian(
                start.x() + (end.x() - start.x()) * u,
                start.y() + (end.y() - start.y()) * u
            );
        }
        double om = 1.0 - u;
        double x = om * om * start.x() + 2.0 * om * u * control.x() + u * u * end.x();
        double y = om * om * start.y() + 2.0 * om * u * control.y() + u * u * end.y();
        return Vector2D.cartesian(x, y);
    }

    public double tangentAt(double t) {
        double u = Math.max(0.0, Math.min(1.0, t));
        double dx, dy;
        if (control == null) {
            dx = end.x() - start.x();
            dy = end.y() - start.y();
        } else {
            double om = 1.0 - u;
            dx = 2.0 * om * (control.x() - start.x()) + 2.0 * u * (end.x() - control.x());
            dy = 2.0 * om * (control.y() - start.y()) + 2.0 * u * (end.y() - control.y());
        }
        if (Math.hypot(dx, dy) < 1e-6) {
            return endHeadingRad;
        }
        return Math.atan2(dy, dx);
    }

    public double headingAt(double t) {
        double u = Math.max(0.0, Math.min(1.0, t));
        if (headingMode == HeadingMode.CONSTANT) {
            return startHeadingRad;
        }
        if (headingMode == HeadingMode.TANGENT) {
            return tangentAt(u);
        }
        double alpha = Math.min(1.0, u / Math.max(0.05, headingEndT));
        double diff = Angle.normalizeSigned(endHeadingRad - startHeadingRad);
        return Angle.normalizeSigned(startHeadingRad + diff * alpha);
    }

    /** 将给定位置 (x, y) 投影到路径上，返回最近参数 t ∈ [0, 1]。 */
    public double closestT(double x, double y, double minT) {
        if (approxLengthIn < 1e-4) {
            return 1.0;
        }
        if (control == null) {
            double dx = end.x() - start.x();
            double dy = end.y() - start.y();
            double len2 = dx * dx + dy * dy;
            if (len2 < 1e-8) return 1.0;
            double t = ((x - start.x()) * dx + (y - start.y()) * dy) / len2;
            return Math.max(minT, Math.min(1.0, t));
        }
        double bestT = Math.max(0.0, minT);
        double bestD2 = Double.POSITIVE_INFINITY;
        int samples = 40;
        for (int i = 0; i <= samples; i++) {
            double cand = bestT + (1.0 - bestT) * i / samples;
            Vector2D p = pointAt(cand);
            double d2 = (p.x() - x) * (p.x() - x) + (p.y() - y) * (p.y() - y);
            if (d2 < bestD2) {
                bestD2 = d2;
                bestT = cand;
            }
        }
        return bestT;
    }
}
