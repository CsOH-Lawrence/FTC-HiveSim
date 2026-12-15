package com.pedropathing.algorithm;

/** Pedro Pathing 3.x {@code Foresight} 算法容器。 */
public class Foresight implements Algorithm {

    public final ForesightConfig config;

    public Foresight(ForesightConfig config) {
        this.config = config != null ? config : new ForesightConfig();
    }
}
