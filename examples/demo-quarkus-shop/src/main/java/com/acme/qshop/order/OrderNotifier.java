package com.acme.qshop.order;

import io.quarkus.mailer.Mail;
import io.quarkus.mailer.Mailer;
import io.smallrye.common.annotation.Blocking;
import jakarta.enterprise.context.ApplicationScoped;
import jakarta.inject.Inject;
import org.eclipse.microprofile.reactive.messaging.Incoming;

@ApplicationScoped
public class OrderNotifier {

    @Inject
    Mailer mailer;

    @Incoming("order-events-in")
    @Blocking
    public void onOrderEvent(Order order) {
        mailer.send(Mail.withText(order.customerEmail, "Your order " + order.id, "Status: " + order.status));
    }
}
