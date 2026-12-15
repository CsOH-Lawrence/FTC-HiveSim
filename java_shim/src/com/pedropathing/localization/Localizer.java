package com.pedropathing.localization;

import com.pedropathing.math.Pose;

/** Pedro Pathing 3.x 定位器接口。 */
public interface Localizer {

    void setPose(Pose setPose);

    void update();

    MotionState state();

    void reset();

    default Pose pose() {
        MotionState st = state();
        return st != null ? st.pose() : Pose.zero();
    }
}
