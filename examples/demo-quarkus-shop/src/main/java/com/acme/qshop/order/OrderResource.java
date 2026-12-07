package com.acme.qshop.order;

import jakarta.annotation.security.RolesAllowed;
import jakarta.inject.Inject;
import jakarta.validation.Valid;
import jakarta.ws.rs.*;
import jakarta.ws.rs.core.MediaType;
import java.util.List;

@Path("/api/orders")
@Produces(MediaType.APPLICATION_JSON)
@Consumes(MediaType.APPLICATION_JSON)
public class OrderResource {

    @Inject
    OrderService orderService;

    @POST
    public Order place(@Valid PlaceOrderRequest request) {
        return orderService.placeOrder(request);
    }

    @GET
    @Path("/{id}")
    public Order get(@PathParam("id") Long id) {
        return orderService.getOrder(id);
    }

    @GET
    public List<Order> list() {
        return Order.listAll();
    }

    @DELETE
    @Path("{id}")
    @RolesAllowed("admin")
    public void cancel(@PathParam("id") Long id) {
        orderService.cancel(id);
    }
}
