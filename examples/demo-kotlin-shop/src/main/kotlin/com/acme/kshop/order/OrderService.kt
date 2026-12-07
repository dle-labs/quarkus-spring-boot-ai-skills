package com.acme.kshop.order

import com.acme.kshop.inventory.InventoryService
import com.acme.kshop.payment.PaymentClient
import com.acme.kshop.payment.ChargeRequest
import org.springframework.kafka.core.KafkaTemplate
import org.springframework.stereotype.Service
import org.springframework.transaction.annotation.Transactional
import java.math.BigDecimal

@Service
class OrderService(
    private val orderRepository: OrderRepository,
    private val inventoryService: InventoryService,
    private val paymentClient: PaymentClient,
    private val kafkaTemplate: KafkaTemplate<String, OrderEvent>,
) {

    /** Reserves stock, charges the customer and announces the new order. */
    @Transactional
    fun placeOrder(request: PlaceOrderRequest): Order {
        inventoryService.reserve(request.sku, request.quantity)
        val order = Order(
            customerEmail = request.customerEmail,
            sku = request.sku,
            quantity = request.quantity,
            total = BigDecimal.TEN * request.quantity.toBigDecimal(),
        )
        val saved = orderRepository.save(order)
        paymentClient.charge(ChargeRequest(saved.id!!, saved.total))
        saved.status = OrderStatus.PAID
        publish(saved)
        return saved
    }

    fun getOrder(id: Long): Order =
        orderRepository.findById(id).orElseThrow { NoSuchElementException("Order $id") }

    @Transactional
    fun cancel(id: Long) {
        val order = getOrder(id)
        inventoryService.release(order.sku, order.quantity)
        order.status = OrderStatus.CANCELLED
        publish(order)
    }

    private fun publish(order: Order) {
        kafkaTemplate.send("order-events", OrderEvent(order.id!!, order.status))
    }
}
