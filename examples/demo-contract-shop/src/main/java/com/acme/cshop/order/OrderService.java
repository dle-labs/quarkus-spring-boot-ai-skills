package com.acme.cshop.order;

import com.acme.payments.api.PaymentsApi;
import com.acme.payments.model.CreatePaymentRequest;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {

    private final OrderRepository orderRepository;
    private final PaymentsApi paymentsApi;

    public OrderService(OrderRepository orderRepository, PaymentsApi paymentsApi) {
        this.orderRepository = orderRepository;
        this.paymentsApi = paymentsApi;
    }

    @Transactional
    public Order placeOrder(String sku, int quantity) {
        Order order = new Order();
        order.setSku(sku);
        order.setQuantity(quantity);
        Order saved = orderRepository.save(order);
        String paymentId = paymentsApi.createPayment(new CreatePaymentRequest().orderId(saved.getId())).getId();
        saved.setPaymentId(paymentId);
        return saved;
    }

    public Order getOrder(Long id) {
        return orderRepository.findById(id).orElseThrow();
    }
}
