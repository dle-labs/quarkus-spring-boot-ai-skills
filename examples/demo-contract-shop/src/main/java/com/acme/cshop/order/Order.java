package com.acme.cshop.order;

import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.Id;

@Entity
public class Order {
    @Id
    @GeneratedValue
    private Long id;
    private String sku;
    private int quantity;
    private String paymentId;

    public Long getId() { return id; }
    public String getSku() { return sku; }
    public void setSku(String sku) { this.sku = sku; }
    public void setQuantity(int quantity) { this.quantity = quantity; }
    public void setPaymentId(String paymentId) { this.paymentId = paymentId; }
}
