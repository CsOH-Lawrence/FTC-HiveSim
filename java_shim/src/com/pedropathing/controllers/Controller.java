package com.pedropathing.controllers;

import java.util.Map;
import java.util.TreeMap;

/**
 * Pedro Pathing 3.x 控制器抽象（支持比例、前馈与分段控制器）。
 */
public class Controller {

    private final double kP;
    private final TreeMap<Double, Controller> piecewise;

    private Controller(double kP, TreeMap<Double, Controller> piecewise) {
        this.kP = kP;
        this.piecewise = piecewise;
    }

    public static Controller proportional(double kP) {
        return new Controller(kP, null);
    }

    public static Controller proportionalFeedforward(double kF) {
        return new Controller(kF, null);
    }

    public static Controller piecewise(Controller secondary) {
        TreeMap<Double, Controller> map = new TreeMap<>();
        map.put(0.0, secondary);
        return new Controller(secondary != null ? secondary.kP : 0.0, map);
    }

    public Controller put(double threshold, Controller primary) {
        if (piecewise != null && primary != null) {
            piecewise.put(threshold, primary);
        }
        return this;
    }

    public double evaluate(double error) {
        if (piecewise != null && !piecewise.isEmpty()) {
            Map.Entry<Double, Controller> e = piecewise.floorEntry(Math.abs(error));
            Controller c = e != null ? e.getValue() : piecewise.firstEntry().getValue();
            return c != null ? c.kP * error : 0.0;
        }
        return kP * error;
    }

    public double gain() {
        return kP;
    }
}
