package com.pedropathing.api;

import com.pedropathing.math.Pose;
import com.pedropathing.paths.PathBuilder;

/** Pedro Pathing {@code Paths} 工厂（直线段与二次贝塞尔曲线）。 */
public final class Paths {

    private Paths() {}

    public static PathBuilder line(Pose start, Pose end) {
        return new PathBuilder(start, end);
    }

    public static PathBuilder curve(Pose start, Pose control, Pose end) {
        return new PathBuilder(start, control, end);
    }
}
