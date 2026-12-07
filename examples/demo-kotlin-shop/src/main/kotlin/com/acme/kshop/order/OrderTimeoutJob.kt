package com.acme.kshop.order

import org.springframework.scheduling.annotation.Scheduled
import org.springframework.stereotype.Component
import java.time.Duration
import java.time.Instant

@Component
class OrderTimeoutJob(
    private val orderRepository: OrderRepository,
    private val orderService: OrderService,
) {
    @Scheduled(cron = "0 */10 * * * *")
    fun cancelStaleOrders() {
        orderRepository
            .findByStatusAndCreatedAtBefore(OrderStatus.PENDING, Instant.now() - Duration.ofMinutes(30))
            .forEach { orderService.cancel(it.id!!) }
    }
}
