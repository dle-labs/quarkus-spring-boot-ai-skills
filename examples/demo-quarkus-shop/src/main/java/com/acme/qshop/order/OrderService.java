package com.acme.qshop.order;

import com.acme.qshop.inventory.InventoryService;
import com.acme.qshop.payment.PaymentClient;
import com.acme.qshop.payment.PaymentRequest;
import jakarta.enterprise.context.ApplicationScoped;
import jakarta.inject.Inject;
import jakarta.transaction.Transactional;
import jakarta.ws.rs.NotFoundException;
import java.math.BigDecimal;
import java.time.Instant;
import org.eclipse.microprofile.reactive.messaging.Channel;
import org.eclipse.microprofile.reactive.messaging.Emitter;
import org.eclipse.microprofile.rest.client.inject.RestClient;

@ApplicationScoped
public class OrderService {

    @Inject
    InventoryService inventoryService;

    @Inject
    @RestClient
    PaymentClient paymentClient;

    @Inject
    @Channel("order-events")
    Emitter<Order> orderEvents;

    @Transactional
    public Order placeOrder(PlaceOrderRequest request) {
        inventoryService.reserve(request.sku(), request.quantity());
        Order order = new Order();
        order.customerEmail = request.customerEmail();
        order.sku = request.sku();
        order.quantity = request.quantity();
        order.total = BigDecimal.TEN.multiply(BigDecimal.valueOf(request.quantity()));
        order.status = OrderStatus.PENDING;
        order.createdAt = Instant.now();
        order.persist();
        paymentClient.charge(new PaymentRequest(order.id, order.total));
        order.status = OrderStatus.PAID;
        orderEvents.send(order);
        return order;
    }

    public Order getOrder(Long id) {
        Order order = Order.findById(id);
        if (order == null) {
            throw new NotFoundException("Order " + id);
        }
        return order;
    }

    @Transactional
    public void cancel(Long id) {
        Order order = getOrder(id);
        inventoryService.release(order.sku, order.quantity);
        order.status = OrderStatus.CANCELLED;
        orderEvents.send(order);
    }
}
