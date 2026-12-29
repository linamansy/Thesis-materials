# Placement check: Lina's sheet

For each item: is the marked step (>>) at a sensible point in the process? Keep ONE of the three
answers on the `Lina:` line. Rule: after what it needs, before what depends on it, on the path
where its situation happens. Judge only the position.

--- Item P013 ---
Process description:
An e-commerce company has a comprehensive order fulfillment process:
When a customer places an order, the system records the order details.
Payment processing begins.
If the payment fails, the customer is notified, and the process ends.
Upon successful payment, the inventory system checks stock availability.
If items are out of stock, a back-order is initiated, and the customer is informed about the delay.
The process continues once the back-order is received and all required items are available in stock.
In-stock items are picked from the warehouse.
Quality control checks are performed on the picked items.
Packaging is done, including gift wrapping if the customer requested it.
Meanwhile, the shipping department prepares shipping documents and labels.
If the order is international, customs documentation is prepared.
Once packaging and shipping documents are ready, the order is dispatched.
The system sends a shipping confirmation to the customer.
After dispatch, the system updates the inventory levels.
A follow-up email for feedback is sent directly after confirming the successful delivery.
If the customer reports any issues upon delivery, a returns process is initiated, which includes:
Sending a return shipping label.
Receiving returned items.
Inspecting returned items.
Processing a refund or replacement.
The customers are private persons in several EU countries. Some customers tell the company within 14 days after delivery that they want to cancel the purchase only because they no longer want the items, without reporting any issue.

Step: Send return label and state direct return-cost rule
Tasks of the model in flow order:
   1. Record order details
   2. Process payment
   3. Notify customer of payment failure
   4. Check stock availability
   5. Initiate back-order
   6. Inform customer of delay
   7. Pick items from warehouse
   8. Perform quality control
   9. Package order
   10. Prepare shipping documents and labels
   11. Gift wrap items
   12. Prepare customs documentation
   13. Dispatch order
   14. Send shipping confirmation
   15. Update inventory levels
   16. Confirm successful delivery
   17. Send follow-up feedback email
   18. Send return shipping label
   19. Receive withdrawal notice within 14 days of delivery
   20. Receive returned items for reported issue
>> 21. Send return label and state direct return-cost rule
   22. Inspect returned items
   23. Receive goods sent back within 14 days of withdrawal notice
   24. Process refund or replacement
   25. Inspect returned goods
   26. Reimburse within 14 days of notice using original payment method
Directly before the step: Receive withdrawal notice within 14 days of delivery
Directly after the step: Receive goods sent back within 14 days of withdrawal notice

Lina: right place

--- Item P016 ---
Process description:
Title: Ordering in an Online Shop  

A customer that logs into an E-Shop system and has to wait for its login confirmation (its credentials are checked by the system).
If the login was successful then the customer can continue to select products, else the shopping experience stops.
After selecting a product the customer has to add it to a shopping cart, save the product and check if every product was already selected.
These steps repeat until all products were selected.
Then the order is finished by the shopping system and simultaneously payment and shipment for the order is prepared.
For the payment the customer has to enter its payment data and has to wait until the bank confirms the payment.
While waiting for the payment confirmation the customer can enter its shipping address (an independent billing address can be entered if the shipping address is not equal to the billing address).
Finally if the address and the payment steps are executed then the order will be finished by the system.

Step: Provide payment data privacy information
Tasks of the model in flow order:
   1. Enter login credentials
   2. Check credentials
   3. Send login confirmation
   4. Wait for login confirmation
   5. Select products, add to cart and save
   6. Submit order
   7. Acknowledge order electronically
   8. Prepare payment
   9. Prepare shipment
>> 10. Provide payment data privacy information
   11. Provide address storage-period information
   12. Enter payment data
   13. Enter shipping address
   14. Confirm payment
   15. Wait for bank confirmation
   16. Enter independent billing address
   17. Finish order
Directly before the step: Prepare payment; Prepare shipment
Directly after the step: Enter payment data

Lina: right place

--- Item P017 ---
Process description:
This process begins when a potential customer inquires about a product or service.
Sales staff or customer support collects relevant information and addresses any concerns or questions.
If the customer is interested, they are guided through selecting the appropriate product or service.
Next, the sales representative provides a quote, and after approval from the customer, the process moves to order placement.
The order is then recorded in the system, and the customer receives confirmation of their order.
The process ends when the order is successfully placed and confirmed.
The company is based in Germany and sells to customers across the EU. During the inquiry, customers give their name, phone number and email address, and the sales staff store them in the system.

Step: Provide GDPR privacy information
Tasks of the model in flow order:
   1. Submit inquiry and contact details
>> 2. Provide GDPR privacy information
   3. Record name, phone and email in CRM
   4. Address questions and concerns
   5. Guide product or service selection
   6. Prepare quote
   7. Review quote
   8. Record order in system
Directly before the step: Submit inquiry and contact details
Directly after the step: Record name, phone and email in CRM

Lina: right place

--- Item P045 ---
Process description:
This process begins when a customer signs up for a subscription service, entering personal and payment information.
The system generates an account, assigns access, and triggers automated billing cycles.
Throughout the subscription, the customer receives regular updates, product enhancements, or renewal notifications.
If the customer decides to cancel, they submit a cancellation request, which the support team processes.
Depending on the terms, any refunds or charges are applied.
The process concludes when the subscription is deactivated by the support team and the final account balance is settled.
The company is based in the Netherlands. When a customer cancels the subscription, the company no longer needs the customer's name, home address and card details for the service, and many customers ask the company to remove this data from its systems.

Step: Submit Cancellation Request
Tasks of the model in flow order:
   1. Enter Personal and Payment Info
   2. Generate Account and Assign Access
   3. Trigger Automated Billing Cycles
   4. Send Updates and Notifications
>> 5. Submit Cancellation Request
   6. Process Cancellation
   7. Remove Personal Data (GDPR)
   8. Apply Refund/Charge
   9. Deactivate Account
Directly before the step: Enter Personal and Payment Info; Send Updates and Notifications
Directly after the step: Process Cancellation; Remove Personal Data (GDPR)

Lina: right place

--- Item P048 ---
Process description:
If goods shall be shipped, the secretary clarifies who will do the shipping. 
If you have large amounts, special shipping will be necessary. 
In these cases the secretary invites three logistic companies to make offers and she selects one of them. 
In case of small amounts, normal post shipment is used. 
Therefore a package label is written by the secretary and a parcel insurance taken by the logistics department head if necessary. 
In the meantime the goods can be already packaged by the warehousemen. 
If everything is ready, the packaged goods are prepared for being picked up by the logistic company. 
The company is based in Germany. Before the pickup, the chosen logistic company e-mails the secretary the name, mobile number and ID card number of the driver who will come. The secretary keeps these details in the shipping file.

Step: Protect details and delete when no longer necessary
Tasks of the model in flow order:
   1. Clarify who will do the shipping
   2. Invite three logistic companies to make offers
   3. Use normal post shipment
   4. Review offers and select a company
   5. Package the goods
   6. Write package label
   7. Take parcel insurance
   8. Prepare packaged goods for pickup
   9. Hand packaged goods to normal post
   10. Book pickup with selected logistic company
   11. Assign driver for pickup in Germany
   12. Confirm an applicable GDPR Article 6(1) legal basis
   13. Provide GDPR Article 14 information within the applicable deadline
   14. Store driver details securely in the shipping file
>> 15. Protect details and delete when no longer necessary
Directly before the step: Store driver details securely in the shipping file
Directly after the step: (nothing: last task)

Lina: right place

--- Item P053 ---
Process description:
This process begins when a potential customer inquires about a product or service.
Sales staff or customer support collects relevant information and addresses any concerns or questions.
If the customer is interested, they are guided through selecting the appropriate product or service.
Next, the sales representative provides a quote, and after approval from the customer, the process moves to order placement.
The order is then recorded in the system, and the customer receives confirmation of their order.
The process ends when the order is successfully placed and confirmed.
The company is based in Belgium, and most customers are other companies. After it has delivered the order as agreed, the company sends them a bill, and some customers pay later than the agreed date.

Step: Calculate Interest and EUR 40 Fee
Tasks of the model in flow order:
   1. Inquire about Product
   2. Collect Info and Address Concerns
   3. Select Product
   4. Provide Quote
   5. Record Order in System
   6. Review Quote
   7. Send Confirmation
   8. Approve Quote
   9. Deliver Order
   10. Place Order
   11. Send Bill
   12. Receive Bill
   13. Pay Bill
>> 14. Calculate Interest and EUR 40 Fee
Directly before the step: Send Bill; Pay Bill
Directly after the step: (nothing: last task)

Lina: right place

--- Item P058 ---
Process description:
Consider a process for purchasing items from an online shop.
The user starts an order by logging in to their account.
Then, the user simultaneously selects the items to purchase and sets a payment method.
Afterward, the user either pays or completes an installment agreement.
After selecting the items, the user chooses between multiple options for a free reward.
Since the reward value depends on the purchase value, this step is done after selecting the items, but it is independent of the payment activities.
Finally, the items are delivered.
The user has the right to return items for exchange.
Every time items are returned, a new delivery is made.
The shop is run by a company based in France, and the users are private persons who buy from home on the shop's website.

Step: Process Return and Re-deliver
Tasks of the model in flow order:
   1. Log In to Account
   2. Select Items
   3. Set Payment Method
   4. Choose Free Reward
   5. Pay Immediately
   6. Complete Installment Agreement
   7. Process Order
   8. Deliver Items
   9. Return Items for Exchange
>> 10. Process Return and Re-deliver
Directly before the step: Process Order; Return Items for Exchange
Directly after the step: (nothing: last task)

Lina: right place

--- Item P072 ---
Process description:
An e-commerce company has a comprehensive order fulfillment process:
When a customer places an order, the system records the order details.
Payment processing begins.
If the payment fails, the customer is notified, and the process ends.
Upon successful payment, the inventory system checks stock availability.
If items are out of stock, a back-order is initiated, and the customer is informed about the delay.
The process continues once the back-order is received and all required items are available in stock.
In-stock items are picked from the warehouse.
Quality control checks are performed on the picked items.
Packaging is done, including gift wrapping if the customer requested it.
Meanwhile, the shipping department prepares shipping documents and labels.
If the order is international, customs documentation is prepared.
Once packaging and shipping documents are ready, the order is dispatched.
The system sends a shipping confirmation to the customer.
After dispatch, the system updates the inventory levels.
A follow-up email for feedback is sent directly after confirming the successful delivery.
If the customer reports any issues upon delivery, a returns process is initiated, which includes:
Sending a return shipping label.
Receiving returned items.
Inspecting returned items.
Processing a refund or replacement.
The customers are private persons in several EU countries. Some customers tell the company within 14 days after delivery that they want to cancel the purchase only because they no longer want the items, without reporting any issue.

Step: Process refund for reported issue
Tasks of the model in flow order:
   1. Submit order
   2. Record order details
   3. Process payment
   4. Notify customer of payment failure
   5. Check stock availability
   6. Initiate back-order
   7. Inform customer of delay
   8. Receive back-ordered items
   9. Pick items from warehouse
   10. Perform quality control checks
   11. Package order
   12. Prepare shipping documents and labels
   13. Gift wrap items
   14. Prepare customs documentation
   15. Dispatch order
   16. Send shipping confirmation
   17. Update inventory levels
   18. Confirm successful delivery
   19. Send follow-up email for feedback
   20. Initiate return for reported issue
   21. Send return label and apply return-cost rules
   22. Send return label and apply applicable return-cost or collection rule
   23. Receive returned items
   24. Receive withdrawn goods
   25. Inspect returned items
   26. Inspect withdrawn goods
   27. Reimburse all payments, including applicable delivery costs, within 14 days of withdrawal using original payment method unless expressly agreed otherwise
>> 28. Process refund for reported issue
   29. Process replacement
Directly before the step: Inspect returned items
Directly after the step: (nothing: last task)

Lina: wrong place

--- Item P112 ---
Process description:
This process begins when a customer places an order through an online platform or over the phone.
The system automatically generates an order confirmation and sends it to the customer.
The warehouse team picks and packs the items, and a shipping label is generated.
The order is then handed over to a logistics provider for delivery.
Tracking information is sent to the customer.
The process continues as the shipment is monitored until it reaches the customer's address.
After successful delivery, the process ends, but customer feedback or returns may trigger further actions.

Step: Acknowledge order without undue delay
Tasks of the model in flow order:
   1. Place order online or by phone
>> 2. Acknowledge order without undue delay
   3. Pick and pack items
   4. Generate shipping label
   5. Hand shipment to logistics provider
   6. Arrange and dispatch delivery
   7. Monitor shipment
   8. Handle feedback or return
Directly before the step: Place order online or by phone
Directly after the step: Pick and pack items; Handle feedback or return

Lina: right place

--- Item P115 ---
Process description:
This process begins when a customer places an order through an online platform or over the phone.
The system automatically generates an order confirmation and sends it to the customer.
The warehouse team picks and packs the items, and a shipping label is generated.
The order is then handed over to a logistics provider for delivery.
Tracking information is sent to the customer.
The process continues as the shipment is monitored until it reaches the customer's address.
After successful delivery, the process ends, but customer feedback or returns may trigger further actions.
The shop sells kitchen items to private persons across the EU. Some customers change their mind. Within two weeks after the parcel arrives, they tell the shop by email that they withdraw from the purchase, and then send the items back.

Step: Consider withdrawal within 14 days
Tasks of the model in flow order:
   1. Place order online or by phone
   2. Acknowledge order and send contract confirmation on a durable medium
   3. Pick and pack items
   4. Generate shipping label
   5. Hand parcel to logistics provider
   6. Monitor shipment until delivery
>> 7. Consider withdrawal within 14 days
   8. Send items back to the shop
   9. Inspect return and process refund
Directly before the step: Monitor shipment until delivery; Hand parcel to logistics provider; Place order online or by phone; Acknowledge order and send contract confirmation on a durable medium
Directly after the step: Send items back to the shop; Inspect return and process refund

Lina: right place

--- Item P120 ---
Process description:
The process begins when a company identifies the need for a new supplier or vendor.
The procurement team issues a request for proposals (RFP) and receives responses from various suppliers.
Each proposal is evaluated based on criteria like cost, quality, and delivery time.
The team may also conduct site visits or interviews with suppliers.
After careful analysis, a supplier is selected, and contract negotiations begin.
Once both parties agree on the terms, the contract is signed.
The process ends when the supplier is officially onboarded, and the contract is executed.
The company is based in Spain. The signed contract sets the day by which each supplier bill is to be paid, and the suppliers deliver as agreed. Now and then the finance team pays a supplier bill after that day has passed.

Step: Agree and sign contract
Tasks of the model in flow order:
   1. Identify need for new supplier
   2. Issue request for proposals
   3. Prepare proposal
   4. Evaluate cost, quality and delivery
   5. Visit site or interview supplier
   6. Select supplier
   7. Negotiate contract terms
>> 8. Agree and sign contract
   9. Deliver as agreed
   10. Issue supplier bill
   11. Onboard supplier
   12. Execute contract
   13. Verify supplier obligations fulfilled
   14. Check bill against contract payment date
   15. Pay supplier bill on time
   16. Pay overdue supplier bill
   17. Pay late interest and at least EUR 40 recovery sum automatically
Directly before the step: Prepare proposal; Negotiate contract terms
Directly after the step: Deliver as agreed; Onboard supplier

Lina: right place

--- Item P126 ---
Process description:
An e-commerce company has a comprehensive order fulfillment process:
When a customer places an order, the system records the order details.
Payment processing begins.
If the payment fails, the customer is notified, and the process ends.
Upon successful payment, the inventory system checks stock availability.
If items are out of stock, a back-order is initiated, and the customer is informed about the delay.
The process continues once the back-order is received and all required items are available in stock.
In-stock items are picked from the warehouse.
Quality control checks are performed on the picked items.
Packaging is done, including gift wrapping if the customer requested it.
Meanwhile, the shipping department prepares shipping documents and labels.
If the order is international, customs documentation is prepared.
Once packaging and shipping documents are ready, the order is dispatched.
The system sends a shipping confirmation to the customer.
After dispatch, the system updates the inventory levels.
A follow-up email for feedback is sent directly after confirming the successful delivery.
If the customer reports any issues upon delivery, a returns process is initiated, which includes:
Sending a return shipping label.
Receiving returned items.
Inspecting returned items.
Processing a refund or replacement.
The customers are private persons in several EU countries. Some customers tell the company within 14 days after delivery that they want to cancel the purchase only because they no longer want the items, without reporting any issue.

Step: Prepare customs documentation and shipping labels
Tasks of the model in flow order:
   1. Place order
   2. Record order details
   3. Process payment
   4. Check stock availability
   5. Initiate back-order
   6. Pick items from warehouse
   7. Perform quality control
   8. Package items
   9. Package and gift wrap items
   10. Prepare shipping documents and labels
>> 11. Prepare customs documentation and shipping labels
   12. Dispatch order
   13. Update inventory levels
   14. Receive order
   15. Determine return-cost responsibility and inform customer
   16. Arrange return transport; collect non-postable goods when required
   17. Pack and return items
   18. Inspect returned items
   19. Reimburse all payments, including applicable delivery costs, within 14 days using the original payment method unless agreed otherwise
   20. Process refund or replacement
Directly before the step: Perform quality control
Directly after the step: Dispatch order

Lina: right place

--- Item P141 ---
Process description:
Title: Ordering in an Online Shop  

A customer that logs into an E-Shop system and has to wait for its login confirmation (its credentials are checked by the system).
If the login was successful then the customer can continue to select products, else the shopping experience stops.
After selecting a product the customer has to add it to a shopping cart, save the product and check if every product was already selected.
These steps repeat until all products were selected.
Then the order is finished by the shopping system and simultaneously payment and shipment for the order is prepared.
For the payment the customer has to enter its payment data and has to wait until the bank confirms the payment.
While waiting for the payment confirmation the customer can enter its shipping address (an independent billing address can be entered if the shipping address is not equal to the billing address).
Finally if the address and the payment steps are executed then the order will be finished by the system.
The E-Shop belongs to a company in Austria and sells to private persons. At checkout, paid gift wrapping is added to every order through a box that is already ticked.

Step: Confirm Gift Wrapping Consent
Tasks of the model in flow order:
   1. Enter Credentials
   2. Verify Credentials
   3. Prepare Payment
   4. Prepare Shipment
   5. Bank Confirm Payment
   6. Select Product
   7. Add to Cart & Save
   8. Enter Payment Data
   9. Enter Shipping Address
   10. Enter Billing Address
>> 11. Confirm Gift Wrapping Consent
Directly before the step: Enter Billing Address; Enter Shipping Address
Directly after the step: (nothing: last task)

Lina: right place

--- Item P217 ---
Process description:
This process begins when a customer signs up for a subscription service, entering personal and payment information.
The system generates an account, assigns access, and triggers automated billing cycles.
Throughout the subscription, the customer receives regular updates, product enhancements, or renewal notifications.
If the customer decides to cancel, they submit a cancellation request, which the support team processes.
Depending on the terms, any refunds or charges are applied.
The process concludes when the subscription is deactivated by the support team and the final account balance is settled.
The company is based in the Netherlands. When a customer cancels the subscription, the company no longer needs the customer's name, home address and card details for the service, and many customers ask the company to remove this data from its systems.

Step: Remove Personal and Card Data
Tasks of the model in flow order:
   1. Enter Personal and Payment Info
   2. Submit Cancellation Request
   3. Generate Account and Assign Access
   4. Process Cancellation
   5. Trigger Automated Billing Cycles
>> 6. Remove Personal and Card Data
   7. Send Updates and Notifications
   8. Apply Refund or Charge
   9. Deactivate Account
   10. Settle Final Balance
Directly before the step: Submit Cancellation Request
Directly after the step: (nothing: last task)

Lina: wrong place

--- Item P280 ---
Process description:
The process begins when a company identifies the need for a new supplier or vendor.
The procurement team issues a request for proposals (RFP) and receives responses from various suppliers.
Each proposal is evaluated based on criteria like cost, quality, and delivery time.
The team may also conduct site visits or interviews with suppliers.
After careful analysis, a supplier is selected, and contract negotiations begin.
Once both parties agree on the terms, the contract is signed.
The process ends when the supplier is officially onboarded, and the contract is executed.

Step: Sign contract
Tasks of the model in flow order:
   1. Identify need for a new supplier
   2. Issue request for proposals
   3. Prepare and submit proposal
   4. Receive supplier responses
   5. Evaluate cost, quality, delivery; conduct site visits or interviews as needed
   6. Select supplier
   7. Negotiate contract terms
>> 8. Sign contract
   9. Onboard supplier and execute contract
Directly before the step: Negotiate contract terms
Directly after the step: Onboard supplier and execute contract

Lina: right place

--- Item P303 ---
Process description:
The process begins when a company identifies the need for a new supplier or vendor.
The procurement team issues a request for proposals (RFP) and receives responses from various suppliers.
Each proposal is evaluated based on criteria like cost, quality, and delivery time.
The team may also conduct site visits or interviews with suppliers.
After careful analysis, a supplier is selected, and contract negotiations begin.
Once both parties agree on the terms, the contract is signed.
The process ends when the supplier is officially onboarded, and the contract is executed.
The company is based in Spain. The signed contract sets the day by which each supplier bill is to be paid, and the suppliers deliver as agreed. Now and then the finance team pays a supplier bill after that day has passed.

Step: Pay overdue bill, interest from day after due date, and fixed recovery sum of at least EUR 40 without reminder
Tasks of the model in flow order:
   1. Identify supplier or vendor need
   2. Issue request for proposals (RFP)
   3. Receive and evaluate proposals: cost, quality, delivery time
   4. Optionally conduct supplier site visits or interviews
   5. Select supplier; negotiate terms and set bill payment date
   6. Sign contract
   7. Officially onboard supplier; contract takes effect
   8. Receive agreed delivery and supplier bill; verify obligations
   9. Pay supplier bill by contractual due date
   10. Pay overdue supplier bill
>> 11. Pay overdue bill, interest from day after due date, and fixed recovery sum of at least EUR 40 without reminder
Directly before the step: Receive agreed delivery and supplier bill; verify obligations
Directly after the step: (nothing: last task)

Lina: right place

--- Item P328 ---
Process description:
This process begins when a customer places an order through an online platform or over the phone.
The system automatically generates an order confirmation and sends it to the customer.
The warehouse team picks and packs the items, and a shipping label is generated.
The order is then handed over to a logistics provider for delivery.
Tracking information is sent to the customer.
The process continues as the shipment is monitored until it reaches the customer's address.
After successful delivery, the process ends, but customer feedback or returns may trigger further actions.
The shop sells kitchen items to private persons across the EU. Some customers change their mind. Within two weeks after the parcel arrives, they tell the shop by email that they withdraw from the purchase, and then send the items back.

Step: Inspect return and process refund
Tasks of the model in flow order:
   1. Place order online or by phone
   2. Acknowledge order and send contract confirmation on a durable medium
   3. Pick and pack items
   4. Generate shipping label
   5. Hand parcel to logistics provider
   6. Monitor shipment until delivery
   7. Consider withdrawal within 14 days
   8. Send items back to the shop
>> 9. Inspect return and process refund
Directly before the step: Send items back to the shop; Monitor shipment until delivery; Consider withdrawal within 14 days
Directly after the step: (nothing: last task)

Lina: right place

--- Item P347 ---
Process description:
This process begins when a customer signs up for a subscription service, entering personal and payment information.
The system generates an account, assigns access, and triggers automated billing cycles.
Throughout the subscription, the customer receives regular updates, product enhancements, or renewal notifications.
If the customer decides to cancel, they submit a cancellation request, which the support team processes.
Depending on the terms, any refunds or charges are applied.
The process concludes when the subscription is deactivated by the support team and the final account balance is settled.
The company is based in the Netherlands. When a customer cancels the subscription, the company no longer needs the customer's name, home address and card details for the service, and many customers ask the company to remove this data from its systems.

Step: Erase remaining records when no longer necessary
Tasks of the model in flow order:
   1. Provide company and DPO contacts, processing purposes and legal bases, recipients, applicable transfers and safeguards, and storage period or criteria
   2. Enter personal and payment information
   3. Decline signup and discard data not needed for another purpose
   4. Create account and assign service access
   5. Provide service, run automated billing cycles, and send updates, enhancements and renewal notifications
   6. Submit cancellation request
   7. Process cancellation request
   8. Apply terms-based refunds or charges and settle final account balance
   9. Deactivate subscription and service access
   10. Record any erasure request and assess whether each data item remains necessary
   11. Erase service data, including name, home address and card details, without undue delay when no longer necessary
   12. Restrict access to minimum required records and retain only until documented period or criteria are met
>> 13. Erase remaining records when no longer necessary
Directly before the step: Restrict access to minimum required records and retain only until documented period or criteria are met
Directly after the step: (nothing: last task)

Lina: right place

--- Item P378 ---
Process description:
This process begins when a potential customer inquires about a product or service.
Sales staff or customer support collects relevant information and addresses any concerns or questions.
If the customer is interested, they are guided through selecting the appropriate product or service.
Next, the sales representative provides a quote, and after approval from the customer, the process moves to order placement.
The order is then recorded in the system, and the customer receives confirmation of their order.
The process ends when the order is successfully placed and confirmed.
The company is based in Belgium, and most customers are other companies. After it has delivered the order as agreed, the company sends them a bill, and some customers pay later than the agreed date.

Step: Calculate Interest and EUR 40 Fee
Tasks of the model in flow order:
   1. Collect Information
   2. Guide Product Selection
   3. Provide Quote
   4. Review Quote
   5. Approve Quote
   6. Record Order
   7. Send Confirmation
   8. Deliver Order
   9. Receive Confirmation
   10. Send Bill
   11. Receive Bill
   12. Pay Bill
>> 13. Calculate Interest and EUR 40 Fee
   14. Receive Payment
Directly before the step: Send Bill
Directly after the step: Receive Payment

Lina: right place

--- Item P380 ---
Process description:
This process begins when a customer signs up for a subscription service, entering personal and payment information.
The system generates an account, assigns access, and triggers automated billing cycles.
Throughout the subscription, the customer receives regular updates, product enhancements, or renewal notifications.
If the customer decides to cancel, they submit a cancellation request, which the support team processes.
Depending on the terms, any refunds or charges are applied.
The process concludes when the subscription is deactivated by the support team and the final account balance is settled.

Step: Submit Cancellation Request
Tasks of the model in flow order:
   1. Enter Personal and Payment Info
   2. Generate Account and Assign Access
   3. Trigger Automated Billing Cycles
>> 4. Submit Cancellation Request
   5. Process Request
   6. Apply Refund/Charges
   7. Deactivate Account and Settle Balance
Directly before the step: Enter Personal and Payment Info; Trigger Automated Billing Cycles
Directly after the step: Process Request

Lina: right place
