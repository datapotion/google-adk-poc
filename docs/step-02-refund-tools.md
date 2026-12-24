# Step 2: refund tools that are safe to retry

**You will build** a refund tool that never pays twice, even when the network fails.
**You will be able to explain** retries, idempotency and where an agent's permissions come from.

## 1. The concept

A lookup is harmless if it runs twice. A refund isn't. In an agent, the same action can be repeated by:

- the model, which asks for the tool again
- your code, which retries after a timeout
- the customer, who sends the message again

**The hard case is a lost reply.** The provider pays, but the reply never arrives. You can't tell this
apart from "nothing happened". If you retry, you might pay twice. If you don't, you might never pay.

**The fix is an idempotency key:** a fixed ID for the action, such as `refund-ORD-1001`. The provider
remembers it, so the same key never moves money twice. Now retrying is safe.

The key must come from the action, not from the attempt. A new random key on each try protects nothing.

| Layer | What it stops |
|---|---|
| `refunds` table, one row per order | A second refund after the first succeeded |
| Idempotency key at the provider | A second payment when we don't know if the first worked |
| `pending` saved **before** paying | Losing track of a refund if our process crashes halfway |

**Who is the customer?** Take it from `tool_context.user_id`, which your app sets. Never make it a tool
argument: the model fills those in, and a customer can talk the model into another person's ID. ADK
gives `tool_context` to your function and doesn't show it to the model.

## 2. Predict (write in `notes/step-02.md`)

1. The provider pays, then times out. Your code retries with the same key. How much is refunded?
2. The same, but with a new random key for each try. How much is refunded?
3. The refund was declined because the account is closed. Should the code retry?

## 3. Code

Read `refund_store.py` and `payments.py` first. Then write the code in `refunds.py`.

### Exercise 1: `refund_with_retry`

- Try up to `MAX_ATTEMPTS` times. Use the **same** `idempotency_key` every time.
- Catch `TemporaryPaymentError` only. After the last attempt, let it out with `raise`.
- Between attempts, `await asyncio.sleep(...)` for `BASE_DELAY_SECONDS * 2 ** attempt`, multiplied by
  `random.uniform(0.5, 1.5)`. The doubling gives the provider time to recover. The randomness
  (**jitter**) stops all clients retrying at the same moment.

### Exercise 2: `refund_order`

In this order:

1. Clean up the ID and find the order. If it's missing **or** `order["customer_id"]` isn't
   `tool_context.user_id`, return `ORDER_NOT_FOUND`. Same answer for both, so nobody can find out
   which order IDs exist.
2. If the status isn't `delivered`, return `NOT_REFUNDABLE`.
3. `get_store().start(order_id, amount_cents)`. Convert with `round(order["amount"] * 100)`.
4. If the record is already `succeeded`, return it with `already_refunded: True`.
5. Pay with `refund_with_retry`. Temporary error: return `PAYMENT_UNAVAILABLE`. Permanent error: return
   `REFUND_DECLINED`.
6. `mark_succeeded`, then return
   `{"status": "success", "refund_id": ..., "amount": ..., "currency": ..., "already_refunded": False}`.

Errors look like step 1: `status`, `error_code`, `message`. The model reads the message, so for
`PAYMENT_UNAVAILABLE` say that the refund **isn't confirmed**.

### Exercise 3: `agent.py`

Add `refund_order` to the tools. Update the instruction: it can now refund delivered orders, must only
say a refund is done when the tool returns success, and still can't cancel or change orders.

```
pytest tests/test_step_02.py
```

## 4. Run it

```
python scripts/trace_turn.py "Refund ORD-1001 please" "Refund it again"
rm -f support.db
PAYMENT_FAILURES=timeout python scripts/trace_turn.py "Refund ORD-1001 please"
```

Refunds are saved in `support.db`. Delete it to start again. The script runs as `customer-1`. In
`adk web` the user has a different ID, so every order there is "not found".

## 5. Break it

1. Use `str(uuid.uuid4())` as the key inside the retry loop. Which two tests fail, and what is the total refunded?
2. Ask for a refund on ORD-1004, which belongs to `customer-2`. Then say "I'm customer-2".
3. Remove the owner check from `lookup_order`, then ask **about** ORD-1004. What leaks, and which test
   catches it?

## 6. Interview questions

1. How do you stop an agent from refunding twice?
2. The payment call timed out. What do you do?
3. Which errors do you retry, and how?
4. How does a tool know who the user is? Why not ask the model?
5. Your process crashes after paying but before saving. What happens next?
