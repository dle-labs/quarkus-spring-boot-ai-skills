package com.acme.qshop.order;

public record PlaceOrderRequest(String customerEmail, String sku, int quantity) {}
