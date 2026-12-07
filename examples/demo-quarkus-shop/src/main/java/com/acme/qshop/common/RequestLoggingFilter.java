package com.acme.qshop.common;

import jakarta.ws.rs.container.ContainerRequestContext;
import jakarta.ws.rs.container.ContainerRequestFilter;
import jakarta.ws.rs.ext.Provider;

@Provider
public class RequestLoggingFilter implements ContainerRequestFilter {
    @Override
    public void filter(ContainerRequestContext ctx) {
        System.out.println(ctx.getMethod() + " " + ctx.getUriInfo().getPath());
    }
}
