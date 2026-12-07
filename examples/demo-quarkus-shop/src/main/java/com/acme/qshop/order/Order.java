package com.acme.qshop.order;

import io.quarkus.hibernate.orm.panache.PanacheEntity;
import jakarta.persistence.Entity;
import jakarta.persistence.Table;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;

/** A customer order (Panache active-record entity). */
@Entity
@Table(name = "orders")
public class Order extends PanacheEntity {
    public String customerEmail;
    public String sku;
    public int quantity;
    public BigDecimal total;
    public OrderStatus status;
    public Instant createdAt;

    public static List<Order> findPendingOlderThan(Instant cutoff) {
        return list("status = ?1 and createdAt < ?2", OrderStatus.PENDING, cutoff);
    }
}
