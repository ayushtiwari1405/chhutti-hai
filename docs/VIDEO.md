# Demo video script (about 2:40, limit 3:00)

## Before recording
- Phone: subscribed to Lucknow, Do Not Disturb on, only the bot chat on screen.
- Laptop: review page already signed in (never show `.env` or the token), sample 01 ready to upload.
- AWS console: crop out the account menu (top right) and anything showing the account ID, including ARNs.
- Do one full rehearsal. Test sends can be repeated.

## Script

| Time | Screen | Say |
|---|---|---|
| 0:00 | Text on black: "6 AM. Fog. Is school open?" | "In a north Indian cold wave, schools close or change timings at a few hours' notice. Parents find out from forwarded messages that may be old, or from another district." |
| 0:18 | Sample 01, the scanned Hindi order, slow zoom | "The real answer is in an official order like this one: a scanned Hindi page on a district website." |
| 0:32 | Review page: upload sample 01 with its official link | "Chhutti Hai turns that order into a message a parent understands. An operator uploads it." |
| 0:45 | Original beside the filled-in fields | "A model reads the Hindi scan and fills in district, dates, classes and timings in seconds. A person checks every field against the original." |
| 1:05 | Blocker "this order expired", then tick Test send | "It refuses to send an expired order. This one is from 2023, so we send it as a clearly labelled test." |
| 1:18 | Exception, note in Hindi and English | "This order doesn't cover council schools. The app won't send until parents are told." |
| 1:32 | Both alert previews, then confirmation with subscriber count | "We see exactly what parents will get, in both languages. No model writes this text." |
| 1:42 | **Laptop and phone in one shot:** press Send now, phone buzzes | (say nothing; let the phone be heard) |
| 1:47 | Tap the voice message on the phone, let a few seconds play | (say nothing; Polly's voice is heard) |
| 1:52 | Open the alert on the phone, tap the official link | "Every alert links back to the official order." |
| 2:02 | Public page on a phone, switch Hindi to English | "Anyone can check their district. With no order on record it says so, and never claims schools are open." |
| 2:15 | README architecture diagram | "It's serverless on AWS: Amplify for the site, API Gateway and Lambda, S3 for the orders, DynamoDB, and one SAM template. Reading is done by Gemini, because Bedrock is blocked on our new account." |
| 2:25 | Console: Lambda logs, DynamoDB table (no chat IDs), Amplify app | "Here it is running." |
| 2:35 | Site address and repo link | "Next: Urdu and more languages, checked by native readers. Chhutti Hai: the answer from the actual order, in your language." |

## Optional: taking back a mistake (10 seconds, after 2:02)
Tick **Test send**, choose **Test withdrawal**, and send. Say: "If we ever get one wrong, everyone who received it is told." Trim elsewhere to stay under 3:00.

## Saying where the model runs
Reading uses the Gemini API, not an AWS service. Don't call it Bedrock on screen or in the voiceover. The AWS scene (2:15 to 2:35) should show what AWS does: the site, API, functions, storage and database.

Upload a minute before recording if the model is slow or busy; the fields are saved with the order.

## If a real order is in force that day
Send it without Test send, and show it on the public page at 2:02. Check every field against the original first.
