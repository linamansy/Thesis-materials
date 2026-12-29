# Legal-task classifier: check sheet

For each item: is the task a LEGAL step (meets a legal duty or right) or a NORMAL business step?
Look only at the task name (the other tasks are there for context). Delete the word that does not apply
on the `Lina:` line. The condition is in the grey line at the bottom; try not to look at it first.

## 1. Settle Bill

Classifier: **NORMAL**

Other tasks of the model: Check if Product in Stock; Withdraw from Warehouse; Reorder from Wholesaler; Demand Delivery Delay Penalty; Register in Stock Management System; Check if Whole Order Ready; Request Courier; Pack Products; Ship Products; Deliver Product; Bill Company

Lina: right

<sub>gemma_rep1 C2/46.1</sub>

## 2. Collect Info & Address Concerns

Classifier: **NORMAL**

Other tasks of the model: Inquire about Product; Select Product/Service; Review Quote; Approve Quote; Place Order; Store Contact Details in System; Guide Product Selection; Provide Quote; Record Order in System

Lina: right

<sub>gemma_rep1 C1/01.1</sub>

## 3. Pay Immediately

Classifier: **NORMAL**

Other tasks of the model: Log In to Account; Select Items; Set Payment Method; Complete Installment Agreement; Choose Free Reward; Return Items for Exchange; Finalize Order; Deliver Items

Lina: right

<sub>gemma_rep2 C2/19.1</sub>

## 4. Read Order from Management System

Classifier: **NORMAL**

Other tasks of the model: Withdraw from Warehouse; Reorder from Wholesaler; Demand Delivery Delay Penalty; Register in Stock Management System; Product Arrives; Select Next Product; Request Courier; Pack Products; Ship Order

Lina: right

<sub>gemma_rep2 C2/46</sub>

## 5. Deliver Product

Classifier: **NORMAL**

Other tasks of the model: Check if Product in Stock; Withdraw from Warehouse; Reorder from Wholesaler; Demand Delivery Delay Penalty; Register in Stock Management System; Select Next Product; Request Courier; Pack Products; Ship Products; Settle Bill; Bill Company; Process Penalty Claim

Lina: right

<sub>gemma_rep2 C1/46.1</sub>

## 6. Guide Product Selection

Classifier: **NORMAL**

Other tasks of the model: Inquire about Product/Service; Select Product/Service; Approve Quote; Place Order; Receive Confirmation; Collect Info & Address Concerns; Provide Quote; Record Order in System; Send Confirmation

Lina: right

<sub>gemma_rep1 C3/01.1</sub>

## 7. Prepare Customs Documentation

Classifier: **LEGAL** (Comply with customs regulations required by law)

Other tasks of the model: Place Order; Record Order Details; Process Payment; Notify Payment Failure; Check Stock Availability; Initiate Back-order and Inform Customer; Pick Items from Warehouse; Quality Control Check; Package Items (incl. Gift Wrap); Prepare Shipping Docs & Labels; Dispatch Order; Send Shipping Confirmation; Update Inventory Levels; Send Follow-up Feedback Email; Send Return Label; Receive Items; Inspect Items; Process Refund/Replacement

Lina: right

<sub>gemma_rep1 C2/17.1</sub>

## 8. Select Product/Service

Classifier: **NORMAL**

Other tasks of the model: Inquire about Product; Approve Quote; Place Order; Receive Invoice; Pay Invoice; Collect Info & Address Concerns; Provide Quote; Record Order in System; Confirm Order; Deliver Order; Send Bill; Apply Late Fees & Interest

Lina: right

<sub>gemma_rep1 C2/01.2</sub>

## 9. Inspect Quality

Classifier: **NORMAL**

Other tasks of the model: Check Stock Threshold; Place Order with Supplier; Update Expected Delivery Date; Record in System & Shelve; Update Final Inventory Levels; Settle Bill; Apply Late Payment Interest/Fees; Prepare Goods; Deliver Goods & Bill

Lina: right

<sub>gemma_rep3 C2/03.1</sub>

## 10. Send Bill

Classifier: **NORMAL**

Other tasks of the model: Inquire about Product; Select Product; Review Quote; Approve Quote; Place Order; Receive Confirmation; Receive Bill; Pay Bill; Collect Info and Address Concerns; Guide Product Selection; Provide Quote; Record Order in System; Send Confirmation; Deliver Order

Lina: right

<sub>gemma_rep1 C1/01.2</sub>
