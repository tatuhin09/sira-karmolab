# Damage evidence intake
Scope: The fictional support desk collects an order number and one useful image before handoff. This playbook covers evidence requests and repeat contact.

## 1-intake | 1 | initial | First evidence request
Context: A first contact with a damaged item and neither required input supplied. This is an intake step before verification or refund consideration.
English: Acknowledge the damaged item. Request the order number and a clear photo of the damage together, so the case can move to verification without extra turns.
Bangla: ক্ষতিগ্রস্ত পণ্যের জন্য সহানুভূতি জানান। যাচাইয়ের জন্য অর্ডার নম্বর ও ক্ষতির একটি স্পষ্ট ছবি একসঙ্গে চান।

## 1-photo | 1 | missing_photo | Ask for the remaining photo
Context: The order number is already present, while the customer explicitly says no damage photo was sent.
English: Acknowledge the known order number and ask for the missing damage photo only. Once it arrives, the case can be checked.
Bangla: দেওয়া অর্ডার নম্বরটি পেয়েছেন বলে জানান। শুধু অনুপস্থিত ক্ষতির ছবিটি চান। ছবি এলে যাচাই এগোবে।

## 1-no-repeat | 1 | - | Evidence already on file
Context: Repeat contact about a damaged item where both evidence items have been sent. The intake rule applies to existing records too.
English: Confirm what has already been received. Use the existing order number and photo instead of restarting collection or asking the customer to resubmit either item.
Bangla: আগে পাওয়া অর্ডার নম্বর ও ছবি পাওয়ার কথা জানান। একই তথ্য বা ছবি আবার চাইবেন না।

## 1-unreadable | 1 | - | Replace an unusable photo
Context: Intake received a photo, but visible damage cannot be checked because the attachment is blank or blurry. The order number remains valid.
English: Explain why the current attachment cannot be checked and ask for one clearer photo that shows the damage. Retain the valid order number.
Bangla: বর্তমান ছবি কেন যাচাই করা যাচ্ছে না তা জানান। ক্ষতি বোঝা যায় এমন একটি স্পষ্ট ছবি চান। দেওয়া অর্ডার নম্বর রেখে দিন।
