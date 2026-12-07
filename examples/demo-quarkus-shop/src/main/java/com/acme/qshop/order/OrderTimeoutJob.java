package com.acme.qshop.order;

import io.quarkus.scheduler.Scheduled;
import jakarta.enterprise.context.ApplicationScoped;
import jakarta.inject.Inject;
import jakarta.transaction.Transactional;
import java.time.Duration;
import java.time.Instant;

@ApplicationScoped
public class OrderTimeoutJob {

    @Inject
    OrderService orderService;

    /** Cancels orders that stayed unpaid for more than 30 minutes. */
    @Scheduled(every = "5m")
    @Transactional
    void cancelStaleOrders() {
        for (Order o : Order.findPendingOlderThan(Instant.now().minus(Duration.ofMinutes(30)))) {
            orderService.cancel(o.id);
        }
    }

    @Scheduled(cron = "0 0 2 ? * *")
    void nightlyReport() {
        long count = Order.count();
        System.out.println("orders: " + count);
    }
}
