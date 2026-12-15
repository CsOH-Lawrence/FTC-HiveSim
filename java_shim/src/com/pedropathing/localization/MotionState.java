package com.pedropathing.localization;

import com.pedropathing.math.Pose;
import com.pedropathing.math.Velocity;

/** 定位器输出的运动状态（位姿 + 速度）。 */
public class MotionState {

    private final Pose pose;
    private final Velocity velocity;

    private MotionState(Pose pose, Velocity velocity) {
        this.pose = pose;
        this.velocity = velocity;
    }

    public static MotionState ofVelocity(Pose pose, Velocity velocity) {
        return new MotionState(pose, velocity);
    }

    public Pose pose() { return pose; }
    public Velocity velocity() { return velocity; }
}
