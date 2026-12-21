# Google Gemini: what it does, what it costs, where it stops

For people who want to build a talking robot or device with Gemini. Prices and limits were read from Google's pages in December 2026. They change often, so follow the links before you rely on a number. To set E2 up, see [guide chapter 8](guide/08-gemini-and-photos.md).

## The short answer

**One key, one bill, several models.** You do not pay twice for two services. All Gemini API models take money from the same credit balance ([billing](https://aistudio.google.com/docs/billing)). But **each model has its own price and its own limit**. So one model can be used up while the others still work.

```mermaid
flowchart LR
    C[Your credit balance] --> K[One API key]
    K --> L[Live model<br/>hears and speaks]
    K --> T[Text model<br/>hears, sees, thinks]
    K --> S[Speech model<br/>reads text aloud]
```

## Two ways to talk

| | **Live conversation** | **Turn by turn** |
|---|---|---|
| How it feels | You talk back and forth. You can cut in (on a device that cancels its own echo) | You speak, wait, then hear the answer |
| Models | One model hears and speaks | A text model writes the answer, then a speech model reads it |
| Delay | Short | Longer |
| Daily limit at Tier 1 | High: 5,000 requests a day for `gemini-live-1` | **Low for the voice: we saw 100 sentences a day** for each speech model |
| Google's guide | [Live API](https://aistudio.google.com/docs/live-api) | [Speech generation](https://aistudio.google.com/docs/speech-generation) |

E2 uses the live conversation after a wake word ("Hello Hiwonder" or "Hey E2"). He uses turn by turn for typed messages, for things he says by himself (greetings, warnings), and when the live model does not connect.

## The models E2 uses

Paid prices in US dollars ([pricing](https://aistudio.google.com/docs/pricing)). A **token** is a small piece of text or sound. One second of sound out is 25 tokens.

| Job | Model | Price in | Price out |
|---|---|---|---|
| Live conversation | `gemini-live-1` | $0.005 per minute of sound | $0.018 per minute of sound |
| Think, see, understand speech | `gemini-3.5-flash-lite` | $0.30 per million tokens | $2.50 per million tokens |
| Speak | `gemini-3.8-flash-lite-tts` | $0.50 per million tokens | $6 per million tokens, **$12 from 1 January 2027** |
| Spare voice | `gemini-3.1-flash-tts-preview` (an older preview) | $1 per million tokens | $20 per million tokens |

Speech is cheap. A sentence of 5 seconds costs less than a tenth of a cent. **The daily limit stops you long before the money does.**

Camera pictures and the text of the conversation also cost money. In a live conversation, the model charges again for the earlier part of the talk at each turn, so long talks cost more per minute ([best practices](https://aistudio.google.com/docs/live-api/best-practices)).

**Google Search.** Gemini can search before it answers. Gemini 3 and newer paid models share 5,000 free search requests a month, then cost $14 for 1,000. One answer can make more than one search. There is also a daily cap ([pricing](https://aistudio.google.com/docs/pricing)).

## Money and limits are different things

- **Credit** pays for use. With Prepay you buy it in advance. It ends after 12 months. When it reaches zero, every key on that billing account stops working, with error 402 ([billing](https://aistudio.google.com/docs/billing)).
- **A tier** sets the limits. More credit inside the same tier does not raise a daily limit.

| Tier | How to get it | Most you can spend in a month |
|---|---|---|
| Free | No payment | none |
| Tier 1 | Set up billing (usually at least $5) | $250 |
| Tier 2 | $100 added in total | $2,000 |
| Tier 3 | $1,000 added in total | $20,000 or more |

Limits count **per project**, not per key. A second key in the same project gives you nothing more. Daily limits start again at **midnight US Pacific time** ([rate limits](https://aistudio.google.com/docs/rate-limits)). Google does not publish the limit of every model. See yours at <https://aistudio.google.com/rate-limit>.

**The Gemini app is a third way to talk, and a different product.** It is the chat app on your phone, paid by a subscription (Google AI Plus, Pro or Ultra). Your robot cannot use that subscription's allowance, and the subscription does not change your API limits. Pro and Ultra include some Google Cloud credit each month ($10 for Pro) that can pay for the API, if you claim it in AI Studio. **Plus includes none** ([Google AI plans](https://aistudio.google.com/docs/google-ai-plans)).

## Limitations to design for

**Live conversation** ([session management](https://aistudio.google.com/docs/live-api/session-management), [capabilities](https://aistudio.google.com/docs/live-api/capabilities))

- One connection lasts about an hour. Google sends a warning before it closes.
- A connection that receives nothing for 120 seconds is closed.
- With camera pictures, a session ends after 2 minutes unless you turn on *context window compression*. E2 turns it on.
- Sound goes in as 16 kHz and comes out as 24 kHz, 16-bit, one channel. Pictures: at most one per second.
- On a loudspeaker the model can hear itself and think you are talking. You need echo cancellation or headphones. E2's is not good enough, so while he speaks Gemini is sent silence. To cut in, say "Hello Hiwonder": the voice module hears it.

**Speech** ([speech generation](https://aistudio.google.com/docs/speech-generation))

- Text in, sound out. Nothing else.
- When the daily limit is used up, the answer is error 429. Save the sentences you say often, so that your device is not silent.
- Google refused our request to design a child's voice. E2 uses a ready-made young voice and raises its pitch.

**Keys** ([API keys](https://aistudio.google.com/docs/api-key))

- Treat a key like a password. Never put it in code, in a phone app or on GitHub.
- Keep it on the device or on a server you control.

## Error messages

| Error | Meaning | What to do |
|---|---|---|
| 429 | A limit is used up, for one model | Wait, use another model, or move up a tier |
| 402 | The credit is gone | Add credit |
| 401 or 403 | The key is wrong, blocked, or not yet active | Check the key in AI Studio |

E2 says when his voice is used up, and the app shows when it returns. He also says when the credit is gone (error 402), from a sentence saved on the robot while the credit still worked, and the app shows a red banner.
