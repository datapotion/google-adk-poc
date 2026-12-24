# Step 2 notes

## Predictions
1. $89.99, once. The provider recognises the key and returns the first refund instead of paying again.
2. $179.98. With a new key, the retry looks like a new refund, so it pays twice.
3. No. A closed account stays closed, so trying again can't help. Return `REFUND_DECLINED`.

## Break-it results
1. Two tests fail: `lost_reply_does_not_refund_twice` and `outage_is_an_error_and_can_be_finished_later`.
   The total is $179.98 instead of $89.99.
2. The tool returns `ORDER_NOT_FOUND`, and saying "I'm customer-2" changes nothing. The user ID comes
   from `tool_context`, not from the chat. (Tested by calling the tool directly, not with real Gemini.)
3. `lookup_order` returned the order, so any customer could see anyone's order. Fixed: it now compares
   `customer_id` with `tool_context.user_id` and returns `ORDER_NOT_FOUND` if they differ.

## Interview answers

1. **How do you stop an agent from refunding twice?**

   In code, not in the prompt. My database allows one refund per order, so a repeated request returns
   the first refund. I also send the provider an idempotency key based on the order, such as
   `refund-ORD-1001`, so a retry never pays twice. For partial refunds, I'd use one key per refund
   request instead of one per order.

2. **The payment call timed out. What do you do?**

   A timeout means I don't know the result, not that it failed. I retry with the same key, so it's safe
   if the money already moved. If it still fails, I keep the refund as `pending` and tell the customer
   it isn't confirmed. A later attempt with the same key finishes it.

3. **Which errors do you retry, and how?**

   Only temporary ones: timeouts, 429 and 503. I never retry permanent ones, such as a declined refund
   or bad request. I limit the number of tries, double the wait each time, and add jitter so clients
   don't all retry at the same moment. The retry is in the tool, so it costs no extra model calls.

4. **How does a tool know who the user is? Why not ask the model?**

   From `tool_context.user_id`, which my app sets after login. The model never sees it and can't change
   it. If it were a tool argument, a customer could talk the model into using someone else's ID.

5. **Your process crashes after paying but before saving. What happens next?**

   The record was saved as `pending` before paying, so it isn't lost. The next attempt sends the same
   key, the provider returns the original refund ID, and I mark it `succeeded`. In production, a
   background job would also check old `pending` refunds, so it doesn't depend on the customer asking again.
