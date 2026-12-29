# Base cases: do the retrieved rules apply, and do C3's added tasks fit them?

Grouped by base process: read the description and C3's legal tasks once, then answer for each rule.

- **Q1 Does the rule apply to this process?** applies / may apply / does not apply
- **Q2 Do C3's added legal tasks carry out this rule?** yes / partly / no / no task for this rule

C3's requirement is shown once (the 3 runs only differ in wording). C3 and silver labels are hidden at the bottom of each rule.

> Items 1-3 Q1 and item 1 Q2: Lina. All `Claude Q1/Q2` lines: filled by Claude on 25 Nov 2026 at Lina's request (not an independent human check until Lina has reviewed them). Q2 is counted per run (Lina, 25 Nov 2026: "yes only if in all runs" is too strict): "N of 3 runs" = in how many of the 3 C3 runs a task carries out the rule; "part" notes a task that covers only part of the rule.

# Base 06

**Process description:** This process begins when a customer places an order through an online platform or over the phone.
The system automatically generates an order confirmation and sends it to the customer.
The warehouse team picks and packs the items, and a shipping label is generated.
The order is then handed over to a logistics provider for delivery.
Tracking information is sent to the customer.
The process continues as the shipment is monitored until it reaches the customer's address.
After successful delivery, the process ends, but customer feedback or returns may trigger further actions.

**Legal tasks C3 added to the diagram (all rules together):**
- run 1: (none)
- run 2: Request a return; Process return request
- run 3: Acknowledge receipt without undue delay; confirm contract on a durable medium

## 1. CRD-Art8-7: Formal requirements for distance contracts

**Rule:** Consumer Rights Directive (2011/83/EU) - Article 8: Formal requirements for distance contracts
7. The trader shall provide the consumer with the confirmation of the contract concluded, on a durable medium within a reasonable time after the conclusion of the distance contract, and at the latest at the time of the delivery of the goods or before the performance of the service begins. That confirmation shall include:
(a) all the information referred to in Article 6(1) unless the trader has already provided that information to the consumer on a durable medium prior to the conclusion of the distance contract; and
(b) where applicable, the confirmation of the consumer’s prior express consent and acknowledgment in accordance with point (m) of Article 16.

**C3's requirement:** The business must provide the customer with confirmation of the contract on a durable medium within a reasonable time after the contract is concluded and no later than delivery. The confirmation must include the Article 6(1) information unless it was already provided on a durable medium before the contract was concluded, and, where applicable, confirmation of the customer’s prior express consent and acknowledgment under Article 16(m).

Lina Q1: applies

Lina Q2: partly (no over-application; correct task only in run 3. Run 2's return tasks come from a side part of the description, not from a law: the generator picked up a side process instead of the description's main meaning)

<sub>C3 labels: may apply / applies / may apply | silver: indeterminate</sub>

## 2. ECD-Art11-1: Placing of the order

**Rule:** e-Commerce Directive (2000/31/EC) - Article 11: Placing of the order
1. Member States shall ensure, except when otherwise agreed by parties who are not consumers, that in cases where the recipient of the service places his order through technological means, the following principles apply:
- the service provider has to acknowledge the receipt of the recipient's order without undue delay and by electronic means,
- the order and the acknowledgement of receipt are deemed to be received when the parties to whom they are addressed are able to access them.

**C3's requirement:** The business must acknowledge receipt of the customer’s online order electronically and without undue delay. The order and its acknowledgment are received when they are accessible to their intended recipients.

Lina Q1: applies

Claude Q2: 1 of 3 runs (run 3 acknowledges receipt; run 2 adds return tasks, which are not this rule)

<sub>C3 labels: applies / applies / applies | silver: indeterminate</sub>

## 3. CRD-Art18-1: Delivery

**Rule:** Consumer Rights Directive (2011/83/EU) - Article 18: Delivery
1. Unless the parties have agreed otherwise on the time of delivery, the trader shall deliver the goods by transferring the physical possession or control of the goods to the consumer without undue delay, but not later than 30 days from the conclusion of the contract.

**C3's requirement:** The business must deliver the goods by transferring physical possession or control to the customer without undue delay and no later than 30 days after the contract is concluded, unless the parties agreed on another delivery time.

Lina Q1: applies

Claude Q2: 0 of 3 runs (no run adds a delivery-time task)

<sub>C3 labels: may apply / applies / may apply | silver: indeterminate</sub>

# Base 11

**Process description:** This process begins when a customer signs up for a subscription service, entering personal and payment information.
The system generates an account, assigns access, and triggers automated billing cycles.
Throughout the subscription, the customer receives regular updates, product enhancements, or renewal notifications.
If the customer decides to cancel, they submit a cancellation request, which the support team processes.
Depending on the terms, any refunds or charges are applied.
The process concludes when the subscription is deactivated by the support team and the final account balance is settled.

**Legal tasks C3 added to the diagram (all rules together):**
- run 1: Submit cancellation request; Provide GDPR privacy notice and create account using necessary, accurate data; Process cancellation request
- run 2: Provide controller and DPO contacts, purposes, legal basis, interests, recipients, transfers and safeguards, and retention criteria
- run 3: Provide privacy and retention notice

## 4. GDPR-Art13-1: Information to be provided where personal data are collected from the data subject

**Rule:** General Data Protection Regulation (2016/679) - Article 13: Information to be provided where personal data are collected from the data subject
1. Where personal data relating to a data subject are collected from the data subject, the controller shall, at the time when personal data are obtained, provide the data subject with all of the following information:
(a) the identity and the contact details of the controller and, where applicable, of the controller's representative;
(b) the contact details of the data protection officer, where applicable;
(c) the purposes of the processing for which the personal data are intended as well as the legal basis for the processing;
(d) where the processing is based on point (f) of Article 6(1), the legitimate interests pursued by the controller or by a third party;
(e) the recipients or categories of recipients of the personal data, if any;
(f) where applicable, the fact that the controller intends to transfer personal data to a third country or international organisation and the existence or absence of an adequacy decision by the Commission, or in the case of transfers referred to in Article 46 or 47, or the second subparagraph of Article 49(1), reference to the appropriate or suitable safeguards and the means by which to obtain a copy of them or where they have been made available.

**C3's requirement:** When the customer provides personal and payment information at signup, the business must tell the customer the controller’s identity and contact details, and the data protection officer’s contact details where applicable. It must also explain the processing purposes and legal bases, any legitimate interests where relevant, the recipients or categories of recipients, and applicable information about transfers to third countries or international organisations and the safeguards available.

Claude Q1: applies

Claude Q2: 3 of 3 runs (every run adds a privacy-notice task)

<sub>C3 labels: applies / applies / applies | silver: indeterminate</sub>

## 5. GDPR-Art13-2-a: Information to be provided where personal data are collected from the data subject

**Rule:** General Data Protection Regulation (2016/679) - Article 13: Information to be provided where personal data are collected from the data subject
2. In addition to the information referred to in paragraph 1, the controller shall, at the time when personal data are obtained, provide the data subject with the following further information necessary to ensure fair and transparent processing:
(a) the period for which the personal data will be stored, or if that is not possible, the criteria used to determine that period;
(b) the existence of the right to request from the controller access to and rectification or erasure of personal data or restriction of processing concerning the data subject or to object to processing as well as the right to data portability;
(c) where the processing is based on point (a) of Article 6(1) or point (a) of Article 9(2), the existence of the right to withdraw consent at any time, without affecting the lawfulness of processing based on consent before its withdrawal;
(d) the right to lodge a complaint with a supervisory authority;
(e) whether the provision of personal data is a statutory or contractual requirement, or a requirement necessary to enter into a contract, as well as whether the data subject is obliged to provide the personal data and of the possible consequences of failure to provide such data;

**C3's requirement:** When the customer provides personal and payment information at signup, the business must tell the customer how long the information will be stored or how that period is determined, the customer’s relevant data rights and right to complain to a supervisory authority. It must also explain whether providing the information is required to enter into a contract or by law, whether the customer must provide it, and the possible consequences of not doing so; where processing is based on consent, it must explain the right to withdraw consent at any time without affecting earlier lawful processing.

Claude Q1: applies

Claude Q2: 2 of 3 runs, each only part of the rule (runs 2 and 3 name retention; rights and complaint right not named in any run)

<sub>C3 labels: applies / applies / applies | silver: indeterminate</sub>

## 6. GDPR-Art5-1-a: Principles relating to processing of personal data

**Rule:** General Data Protection Regulation (2016/679) - Article 5: Principles relating to processing of personal data
1. Personal data shall be:
(a) processed lawfully, fairly and in a transparent manner in relation to the data subject (‘lawfulness, fairness and transparency’);
(b) collected for specified, explicit and legitimate purposes and not further processed in a manner that is incompatible with those purposes; further processing for archiving purposes in the public interest, scientific or historical research purposes or statistical purposes shall, in accordance with Article 89(1), not be considered to be incompatible with the initial purposes (‘purpose limitation’);
(c) adequate, relevant and limited to what is necessary in relation to the purposes for which they are processed (‘data minimisation’);
(d) accurate and, where necessary, kept up to date; every reasonable step must be taken to ensure that personal data that are inaccurate, having regard to the purposes for which they are processed, are erased or rectified without delay (‘accuracy’);

**C3's requirement:** The business must process the customer’s personal data lawfully, fairly and transparently, and only for specified, explicit and legitimate purposes without using it later for incompatible purposes. It must limit the data to what is necessary, keep it accurate and up to date where needed, and take reasonable steps to erase or correct inaccurate data without delay.

Claude Q1: applies

Claude Q2: 1 of 3 runs (run 1 "necessary, accurate data"); runs 2-3 only transparency via a notice (part of the rule)

<sub>C3 labels: applies / applies / applies | silver: applicable</sub>

# Base 17

**Process description:** An e-commerce company has a comprehensive order fulfillment process:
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

**Legal tasks C3 added to the diagram (all rules together):**
- run 1: Prepare customs documentation; Process refund
- run 2: Prepare customs documentation; Process refund
- run 3: Prepare customs documentation; Send return shipping label

## 7. CRD-Art18-1: Delivery

**Rule:** Consumer Rights Directive (2011/83/EU) - Article 18: Delivery
1. Unless the parties have agreed otherwise on the time of delivery, the trader shall deliver the goods by transferring the physical possession or control of the goods to the consumer without undue delay, but not later than 30 days from the conclusion of the contract.

**C3's requirement:** The company must transfer physical possession or control of the ordered goods to the customer without undue delay and no later than 30 days after the contract is concluded, unless they have agreed otherwise on the delivery time.

Claude Q1: applies

Claude Q2: 0 of 3 runs (added tasks are customs, refund, return label: none about delivery time)

<sub>C3 labels: may apply / applies / applies | silver: indeterminate</sub>

# Base 19

**Process description:** Consider a process for purchasing items from an online shop.
The user starts an order by logging in to their account.
Then, the user simultaneously selects the items to purchase and sets a payment method.
Afterward, the user either pays or completes an installment agreement.
After selecting the items, the user chooses between multiple options for a free reward.
Since the reward value depends on the purchase value, this step is done after selecting the items, but it is independent of the payment activities.
Finally, the items are delivered.
The user has the right to return items for exchange.
Every time items are returned, a new delivery is made.

**Legal tasks C3 added to the diagram (all rules together):**
- run 1: Clearly and prominently provide required pre-contract and return information
- run 2: Immediately before ordering: show required contract information and explicitly acknowledge payment obligation; Deliver items no later than 30 days after contract, unless otherwise agreed
- run 3: Deliver items without undue delay and within 30 days

## 8. CRD-Art18-1: Delivery

**Rule:** Consumer Rights Directive (2011/83/EU) - Article 18: Delivery
1. Unless the parties have agreed otherwise on the time of delivery, the trader shall deliver the goods by transferring the physical possession or control of the goods to the consumer without undue delay, but not later than 30 days from the conclusion of the contract.

**C3's requirement:** The shop must deliver the goods to the user by transferring physical possession or control without undue delay and, unless they have agreed otherwise on the delivery time, no later than 30 days after the contract is concluded.

Claude Q1: applies

Claude Q2: 2 of 3 runs (runs 2 and 3 deliver within 30 days)

<sub>C3 labels: applies / applies / applies | silver: indeterminate</sub>

## 9. CRD-Art6-1-g: Information requirements for distance and off-premises contracts

**Rule:** Consumer Rights Directive (2011/83/EU) - Article 6: Information requirements for distance and off-premises contracts
1. Before the consumer is bound by a distance or off-premises contract, or any corresponding offer, the trader shall provide the consumer with the following information in a clear and comprehensible manner:
(g) the arrangements for payment, delivery, performance, the time by which the trader undertakes to deliver the goods or to perform the services and, where applicable, the trader’s complaint handling policy;
(h) where a right of withdrawal exists, the conditions, time limit and procedures for exercising that right in accordance with Article 11(1), as well as the model withdrawal form set out in Annex I(B);
(i) where applicable, that the consumer will have to bear the cost of returning the goods in case of withdrawal and, for distance contracts, if the goods, by their nature, cannot normally be returned by post, the cost of returning the goods;
(j) that, if the consumer exercises the right of withdrawal after having made a request in accordance with Article 7(3) or Article 8(8), the consumer shall be liable to pay the trader reasonable costs in accordance with Article 14(3);
(k) where a right of withdrawal is not provided for in accordance with Article 16, the information that the consumer will not benefit from a right of withdrawal or, where applicable, the circumstances under which the consumer loses his right of withdrawal;

**C3's requirement:** Before the user is bound, the shop must clearly and comprehensibly provide the arrangements for payment, delivery and performance, the time by which it undertakes to deliver the goods or perform services, and its complaint-handling policy where applicable. It must also provide the conditions, time limit and procedures for exercising any right of withdrawal and the model withdrawal form; where applicable, information about return costs, costs after a request for early performance, and the absence or loss of a right of withdrawal.

Claude Q1: applies

Claude Q2: 2 of 3 runs (runs 1 and 2 give pre-contract information)

<sub>C3 labels: may apply / may apply / may apply | silver: indeterminate</sub>

## 10. CRD-Art8-2: Formal requirements for distance contracts

**Rule:** Consumer Rights Directive (2011/83/EU) - Article 8: Formal requirements for distance contracts
2. If a distance contract to be concluded by electronic means places the consumer under an obligation to pay, the trader shall make the consumer aware in a clear and prominent manner, and directly before the consumer places his order, of the information provided for in points (a), (e), (o) and (p) of Article 6(1).
The trader shall ensure that the consumer, when placing his order, explicitly acknowledges that the order implies an obligation to pay. If placing an order entails activating a button or a similar function, the button or similar function shall be labelled in an easily legible manner only with the words ‘order with obligation to pay’ or a corresponding unambiguous formulation indicating that placing the order entails an obligation to pay the trader. If the trader has not complied with this subparagraph, the consumer shall not be bound by the contract or order.

**C3's requirement:** Directly before the user places an order that creates an obligation to pay, the shop must make the information specified in Article 6(1)(a), (e), (o) and (p) clear and prominent. When the user places the order, the shop must ensure that the user explicitly acknowledges the payment obligation; any button or similar function used to place the order must be labelled “order with obligation to pay” or with an equally clear formulation.

Claude Q1: applies

Claude Q2: 1 of 3 runs fully (run 2: explicit payment-obligation acknowledgement); run 1 only general pre-contract info (part)

<sub>C3 labels: applies / applies / applies | silver: indeterminate</sub>

## 11. ECD-Art6-1: Information to be provided

**Rule:** e-Commerce Directive (2000/31/EC) - Article 6: Information to be provided
In addition to other information requirements established by Community law, Member States shall ensure that commercial communications which are part of, or constitute, an information society service comply at least with the following conditions:
(a) the commercial communication shall be clearly identifiable as such;
(b) the natural or legal person on whose behalf the commercial communication is made shall be clearly identifiable;
(c) promotional offers, such as discounts, premiums and gifts, where permitted in the Member State where the service provider is established, shall be clearly identifiable as such, and the conditions which are to be met to qualify for them shall be easily accessible and be presented clearly and unambiguously;
(d) promotional competitions or games, where permitted in the Member State where the service provider is established, shall be clearly identifiable as such, and the conditions for participation shall be easily accessible and be presented clearly and unambiguously.

**C3's requirement:** The shop must make the reward offer clearly identifiable as a promotion and make the conditions for qualifying for it easily accessible and clear and unambiguous.

Claude Q1: applies

Claude Q2: 0 of 3 runs (no run makes the reward offer and its conditions clear)

<sub>C3 labels: applies / applies / applies | silver: indeterminate</sub>

# Base 45

**Process description:** Title: Ordering in an Online Shop  

A customer that logs into an E-Shop system and has to wait for its login confirmation (its credentials are checked by the system).
If the login was successful then the customer can continue to select products, else the shopping experience stops.
After selecting a product the customer has to add it to a shopping cart, save the product and check if every product was already selected.
These steps repeat until all products were selected.
Then the order is finished by the shopping system and simultaneously payment and shipment for the order is prepared.
For the payment the customer has to enter its payment data and has to wait until the bank confirms the payment.
While waiting for the payment confirmation the customer can enter its shipping address (an independent billing address can be entered if the shipping address is not equal to the billing address).
Finally if the address and the payment steps are executed then the order will be finished by the system.

**Legal tasks C3 added to the diagram (all rules together):**
- run 1: Provide payment-data privacy information; Provide address-data retention information
- run 2: Provide payment data privacy information; Provide address storage-period information
- run 3: (none)

## 12. ECD-Art11-1: Placing of the order

**Rule:** e-Commerce Directive (2000/31/EC) - Article 11: Placing of the order
1. Member States shall ensure, except when otherwise agreed by parties who are not consumers, that in cases where the recipient of the service places his order through technological means, the following principles apply:
- the service provider has to acknowledge the receipt of the recipient's order without undue delay and by electronic means,
- the order and the acknowledgement of receipt are deemed to be received when the parties to whom they are addressed are able to access them.

**C3's requirement:** The E-Shop must acknowledge receipt of the customer’s order electronically without undue delay. The order is received when the E-Shop can access it, and the acknowledgement is received when the customer can access it.

Claude Q1: applies

Claude Q2: 0 of 3 runs (added tasks are privacy/retention info, no order acknowledgement)

<sub>C3 labels: applies / applies / applies | silver: indeterminate</sub>

## 13. GDPR-Art13-1: Information to be provided where personal data are collected from the data subject

**Rule:** General Data Protection Regulation (2016/679) - Article 13: Information to be provided where personal data are collected from the data subject
1. Where personal data relating to a data subject are collected from the data subject, the controller shall, at the time when personal data are obtained, provide the data subject with all of the following information:
(a) the identity and the contact details of the controller and, where applicable, of the controller's representative;
(b) the contact details of the data protection officer, where applicable;
(c) the purposes of the processing for which the personal data are intended as well as the legal basis for the processing;
(d) where the processing is based on point (f) of Article 6(1), the legitimate interests pursued by the controller or by a third party;
(e) the recipients or categories of recipients of the personal data, if any;
(f) where applicable, the fact that the controller intends to transfer personal data to a third country or international organisation and the existence or absence of an adequacy decision by the Commission, or in the case of transfers referred to in Article 46 or 47, or the second subparagraph of Article 49(1), reference to the appropriate or suitable safeguards and the means by which to obtain a copy of them or where they have been made available.

**C3's requirement:** When the customer provides payment data, the shop must give the customer its identity and contact details, and those of its representative and data protection officer where applicable; the purposes and legal basis for processing; any legitimate interests relied on; any recipients or categories of recipients; and, where applicable, information about intended transfers outside the EU, including the relevant adequacy decision or safeguards and how to obtain a copy of them or where they are available.

Claude Q1: applies

Claude Q2: 2 of 3 runs (runs 1 and 2 give payment-data privacy information)

<sub>C3 labels: applies / applies / applies | silver: applicable</sub>

## 14. GDPR-Art13-2-a: Information to be provided where personal data are collected from the data subject

**Rule:** General Data Protection Regulation (2016/679) - Article 13: Information to be provided where personal data are collected from the data subject
2. In addition to the information referred to in paragraph 1, the controller shall, at the time when personal data are obtained, provide the data subject with the following further information necessary to ensure fair and transparent processing:
(a) the period for which the personal data will be stored, or if that is not possible, the criteria used to determine that period;
(b) the existence of the right to request from the controller access to and rectification or erasure of personal data or restriction of processing concerning the data subject or to object to processing as well as the right to data portability;
(c) where the processing is based on point (a) of Article 6(1) or point (a) of Article 9(2), the existence of the right to withdraw consent at any time, without affecting the lawfulness of processing based on consent before its withdrawal;
(d) the right to lodge a complaint with a supervisory authority;
(e) whether the provision of personal data is a statutory or contractual requirement, or a requirement necessary to enter into a contract, as well as whether the data subject is obliged to provide the personal data and of the possible consequences of failure to provide such data;

**C3's requirement:** When the customer provides a shipping address, the shop must tell the customer how long the personal data will be stored or, if that cannot be stated, the criteria used to determine the storage period.

Claude Q1: applies

Claude Q2: 2 of 3 runs (runs 1 and 2 give address storage-period information)

<sub>C3 labels: applies / applies / applies | silver: applicable</sub>

## 15. GDPR-Art6-1: Lawfulness of processing

**Rule:** General Data Protection Regulation (2016/679) - Article 6: Lawfulness of processing
1. Processing shall be lawful only if and to the extent that at least one of the following applies:
(a) the data subject has given consent to the processing of his or her personal data for one or more specific purposes;
(b) processing is necessary for the performance of a contract to which the data subject is party or in order to take steps at the request of the data subject prior to entering into a contract;
(c) processing is necessary for compliance with a legal obligation to which the controller is subject;
(d) processing is necessary in order to protect the vital interests of the data subject or of another natural person;
(e) processing is necessary for the performance of a task carried out in the public interest or in the exercise of official authority vested in the controller;
(f) processing is necessary for the purposes of the legitimate interests pursued by the controller or by a third party, except where such interests are overridden by the interests or fundamental rights and freedoms of the data subject which require protection of personal data, in particular where the data subject is a child.
Point (f) of the first subparagraph shall not apply to processing carried out by public authorities in the performance of their tasks.

**C3's requirement:** The E-Shop may process the customer’s personal data to check login credentials only where at least one lawful basis applies: the customer’s consent for specific purposes; necessity for a contract or steps requested before a contract; compliance with a legal obligation; protection of vital interests; a public-interest task or official authority; or legitimate interests that are not overridden by the customer’s rights and freedoms. Public authorities cannot rely on legitimate interests when processing data in the performance of their tasks.

Claude Q1: applies

Claude Q2: 0 of 3 runs (no run adds a lawful-basis task)

<sub>C3 labels: applies / applies / applies | silver: indeterminate</sub>
