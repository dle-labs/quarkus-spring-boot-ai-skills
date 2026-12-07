package com.acme.kshop.order

import org.springframework.data.jpa.repository.JpaRepository
import java.time.Instant

interface OrderRepository : JpaRepository<Order, Long> {
    fun findByStatusAndCreatedAtBefore(status: OrderStatus, cutoff: Instant): List<Order>
}
