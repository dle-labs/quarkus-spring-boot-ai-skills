package com.acme.qshop.common;

import io.quarkus.vertx.web.Route;
import io.quarkus.vertx.web.RouteBase;
import jakarta.enterprise.context.ApplicationScoped;

@ApplicationScoped
@RouteBase(path = "/ops")
public class HealthRoutes {
    @Route(path = "/ping", methods = Route.HttpMethod.GET)
    String ping() {
        return "pong";
    }
}
