package com.acme.qshop.payment;

import java.math.BigDecimal;

public record PaymentRequest(Long orderId, BigDecimal amount) {}
