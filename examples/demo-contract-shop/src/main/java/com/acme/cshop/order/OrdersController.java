package com.acme.cshop.order;

import com.acme.cshop.api.OrdersApi;
import com.acme.cshop.api.model.PlaceOrderRequest;
import java.util.List;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.RestController;

/** Implements the interface generated from shop-api.yaml; URLs and verbs live in the contract. */
@RestController
public class OrdersController implements OrdersApi {

    private final OrderService orderService;

    public OrdersController(OrderService orderService) {
        this.orderService = orderService;
    }

    @Override
    public ResponseEntity<Order> placeOrder(PlaceOrderRequest request) {
        return ResponseEntity.status(201).body(orderService.placeOrder(request.getSku(), request.getQuantity()));
    }

    @Override
    public ResponseEntity<Order> getOrder(Long orderId) {
        return ResponseEntity.ok(orderService.getOrder(orderId));
    }

    @Override
    public ResponseEntity<List<String>> ordersOrderIdItemsGet(Long orderId) {
        return ResponseEntity.ok(List.of(orderService.getOrder(orderId).getSku()));
    }
}
