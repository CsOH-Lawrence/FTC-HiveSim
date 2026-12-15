package com.pedropathing.paths;

import com.pedropathing.math.Pose;

/**
 * Pedro Pathing 路径构建器（继承 {@link Path}，同时兼容 2.x/3.x 链式写法）。
 */
public class PathBuilder extends Path {

    public PathBuilder() {
        super();
    }

    public PathBuilder(Pose start, Pose end) {
        super(start, end);
    }

    public PathBuilder(Pose start, Pose control, Pose end) {
        super(start, control, end);
    }
}
