package com.acme.kshop.order

import jakarta.persistence.*
import java.math.BigDecimal
import java.time.Instant

enum class OrderStatus { PENDING, PAID, CANCELLED }

/** A customer order. */
@Entity
@Table(name = "orders")
class Order(
    @Id @GeneratedValue var id: Long? = null,
    var customerEmail: String = "",
    var sku: String = "",
    var quantity: Int = 0,
    var total: BigDecimal = BigDecimal.ZERO,
    @Enumerated(EnumType.STRING) var status: OrderStatus = OrderStatus.PENDING,
    var createdAt: Instant = Instant.now(),
)

data class PlaceOrderRequest(val customerEmail: String, val sku: String, val quantity: Int)

data class OrderEvent(val orderId: Long, val status: OrderStatus)
