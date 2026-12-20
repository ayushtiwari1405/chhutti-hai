# Chhutti Hai?

**Is school closed tomorrow? The answer from the actual government order, in your language.**

Live: https://main.d3kvia2p3suyt0.amplifyapp.com
Code: https://github.com/ayushtiwari1405/chhutti-hai
Telegram bot: https://t.me/chutti_hai_alerts_bot

## The problem
In north Indian cold waves, district administrations close schools or change timings at short notice. The order is usually a scanned Hindi page on a district website. Parents mostly hear about it through forwarded messages, which may be old, fake or about another district.

## What I built
An operator uploads the official order. A model reads the scan and fills in district, dates, classes and timings. The operator checks those against the original, sees exactly what parents will get, and confirms.

Parents who follow that district on Telegram get the alert in Hindi or English, as text and as a voice message, with a link to the order. A public page shows the same wording. If an alert turns out to be wrong, the operator can correct or withdraw it, and everyone who received it is told.

A parent who gets a forwarded message can send it to the bot, which replies with the approved orders in force for that district to compare against. It gives no true or false verdict.

It covers four Uttar Pradesh districts: Lucknow, Kanpur Nagar, Budaun and Gorakhpur.

## Safety
A wrong "school closed" message is the worst thing this app could do.
- Nothing is sent until a person confirms it.
- Alert text comes from fixed templates. The model only fills in fields for review.
- Expired orders can be sent only as clearly labelled tests.
- The public page never says schools are open. It says only whether it has an order.

## Where AWS fits
The whole stack is one AWS SAM template.
- **Lambda** runs the API, reads uploads and handles the Telegram webhook.
- **API Gateway** serves the routes.
- **S3** holds the uploaded orders in a private bucket.
- **DynamoDB** stores orders and subscribers.
- **Polly** speaks each alert.
- **SSM Parameter Store** holds the keys and tokens.
- **Amplify** hosts the website.

## Reading the orders, and Bedrock
I planned to read orders with Amazon Bedrock. Every Bedrock call was refused on my new AWS account (`Operation not allowed`), so the app uses the Gemini API (Gemini 3.5 Flash-Lite), which is not an AWS service. Bedrock is still supported in the code by changing one setting, but I could not test it.

On 11 real orders, district, dates and classes were all correct for 9 of the 10 school orders, and the one non-school document was rejected. The miss read "up to class 12" as "Nursery to 12". This is a small test set, which is one more reason a person checks every order.

## What's next
Switch reading to Bedrock once the account allows it, add more districts, and watch district websites so orders don't have to be uploaded by hand.

## AI tools used
- **Claude Code:** planning, coding, testing and documentation, including this writeup.
- **Google Gemini API:** reads uploaded orders while the app is running.
- **Gemini text-to-speech:** the narration in the demo video.
- **Amazon Polly:** the voice messages in the app.

Sample orders are public documents from Uttar Pradesh district websites. Libraries and licences are credited in the README.
