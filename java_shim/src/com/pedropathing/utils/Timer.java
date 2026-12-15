package com.pedropathing.utils;

import com.qualcomm.robotcore.util.ElapsedTime;

/**
 * Pedro 计时器：走模拟器时钟（{@link ElapsedTime}），保证里程计速度微分与物理步长一致。
 */
public class Timer {

    private final ElapsedTime elapsed = new ElapsedTime();

    public void reset() {
        elapsed.reset();
    }

    public long nanoseconds() {
        return (long) Math.max(0.0, elapsed.seconds() * 1e9);
    }

    public double milliseconds() {
        return elapsed.milliseconds();
    }

    public double seconds() {
        return elapsed.seconds();
    }
}
