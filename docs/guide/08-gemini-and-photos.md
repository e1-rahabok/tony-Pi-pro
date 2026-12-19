# 8. Gemini and Google Photos

**Goal:** E2 can think and speak with Gemini. He can also save photos to Google Photos in his own account.

There are two separate parts. Do Part A first, because nothing else works without it. Part B is optional.

```mermaid
flowchart TB
    subgraph One["Part A: Gemini (needed)"]
        K1[Get an API key] --> K2[Turn on billing] --> K3[Put the key<br/>on the robot]
    end
    subgraph Two["Part B: Google Photos (optional)"]
        P1[Own Google account<br/>for the robot] --> P2[Cloud project +<br/>Photos API] --> P3[One-time sign-in<br/>on your laptop] --> P4[Copy the token<br/>to the robot]
    end
```

## Part A. Gemini

**Gemini** is Google's AI. E2 uses it for three jobs.

| Job | Model used |
|---|---|
| Understand speech | `gemini-3.5-flash-lite` (audio in) |
| Look at the camera and think | `gemini-3.5-flash-lite` |
| Speak the answer | `gemini-3.8-flash-lite-tts`, voice "Leda" (live voice uses `gemini-live-1`) |

**Google limits how much each model may speak in a day.** The limit can be small (100 sentences for the speech model, seen on a paid account). When it is used up, E2 uses `gemini-3.1-flash-tts-preview`, which has its own limit and which Google switches off on 30 January 2027. Live voice is a different model, so conversations are not affected. See your limits at <https://aistudio.google.com/rate-limit>.

A **model** is one version of the AI. Model names change. If a model stops working, do this:

1. Open <https://ai.google.dev/gemini-api/docs/models> and pick a current model.
2. Set `TONY_TEXT_MODEL` or `TONY_TTS_MODEL` to it ([chapter 7](07-e2-on-the-robot.md)).

### Get a key

An **API key** is a secret code. It lets a program use Gemini.

1. Go to <https://aistudio.google.com>. Sign in with the Google account that will own the key.
2. Open **Get API key** and create a key. Copy it once. **Treat it like a password.** Anyone who has it can spend your money.
3. Put it on the robot as shown in [chapter 7, step 1](07-e2-on-the-robot.md). Do not put it in any file that goes to GitHub.

### Turn on billing

**Billing** means paying for what you use. The free tier (the free level) is too small for talking. In our test, the speech model allowed only about **10 spoken answers a day**. After that, the robot went silent. The error is "quota exceeded". A **quota** is a limit on use.

1. In AI Studio open **Billing** (or the Google Cloud console for the key's project).
2. Link a billing account to the project that owns the key.
3. Check that the project shows a paid tier.

A common mistake is to pay in one project while the key belongs to another. The key's own project must have billing. In AI Studio, the key list shows each key's project.

### Check that it works

1. On the robot, say "Hello Hiwonder". Wait for the chime (a short sound). Then ask a question. Or type a message in the app.
2. Open `http://<robot-ip>:9040/status`.
3. Look at the `gemini` section. `calls` should go up. `errors` should stay at 0.

### Cost

Light use costs little. Each exchange uses one speech-to-text call and one text-to-speech call. Sometimes it also sends a picture. Check the usage page in AI Studio during your first week. Keep checking it if the robot listens in a busy room.

## Part B. Google Photos

You can ask E2 to take a photo. He saves it to Google Photos. We gave him **his own Google account**, so your personal photos are never touched.

### What the permission allows

The robot asks for only one permission: **"Add to your Google Photos library"** (`photoslibrary.appendonly`). With it, the robot can add pictures. It cannot read, list or delete anything. You can remove its access at any time in the Google account's security settings.

### Step 1. An account for the robot

1. Make a new Google account only for the robot.
2. Turn on 2-step verification (a second check when you sign in).

You will sign in with this account once, on your laptop. **Never give anyone the password, and never give it to an AI assistant.** The next steps do not need you to share the password.

Note: a Google account has 15 GB free for Gmail, Drive and Photos together. If it is full, uploads fail with "remaining storage is not enough".

### Step 2. A Cloud project and the API

An **API** is a way for one program to use another service.

1. Sign in as the robot's account. Open <https://console.cloud.google.com>.
2. Create a project, for example "E2 Photos".
3. Open **APIs and Services, Library**. Find **Photos Library API** and click **Enable**.
4. Open **Google Auth Platform** (or **OAuth consent screen**). OAuth is a way to give access without sharing your password.
5. Create the app: name "E2 Photos", user type **External**.
6. Add the scope `.../auth/photoslibrary.appendonly`. A **scope** is the name of one permission.
7. Add the robot's account as a test user.
8. Open **Clients, Create client**. Choose **Desktop app**.
9. Download the JSON file (a small settings file). Keep it **outside the repository** (the project's code folder), for example in `~/.tonypi/google_client_secret.json`.

### Step 3. Sign in once

```bash
python -m pip install requests
python tools/google_signin.py ~/.tonypi/google_client_secret.json ~/.tonypi/google_token.json --no-browser
```

1. The script prints a link. Open it in a browser **where the robot's account is signed in**.
2. Google shows "Google hasn't verified this app". That is normal for your own app. Click **Continue**.
3. The page then says it is signed in.

The script saves a **token**. A token is a key that can only add photos, and you can revoke it (cancel it). The script never sees a password.

### Step 4. Stop the token expiring after 7 days

In **Testing** mode, a token expires (stops working) after 7 days. Then uploads stop. To avoid this:

1. Open the consent screen settings.
2. **Publish the app to production** (move it out of Testing mode).
3. **Sign in again** (step 3) to get a new token.

Google asks for a home page and a privacy policy link. For a private robot, a page on your own GitHub repository is enough. Publishing your own small app does not make it public in any useful way. Nobody can use it without your client ID and secret.

### Step 5. Copy the token to the robot

```bash
bash tools/deploy_tony.sh --host pi@<robot-ip> --token ~/.tonypi/google_token.json
```

Then delete extra copies of the token from your laptop if you do not need them. The status page shows `"photos_signed_in": true`.

### Test it

1. Ask E2 to take a photo, or ask him to "remember this".
2. Open <https://photos.google.com> as the robot's account.
3. Look for the picture.

When an upload succeeds, E2 deletes his local copy.

## Keep secrets out of the repository

| Secret | Where it lives |
|---|---|
| Gemini API key | `/etc/tonypi/gemini.env` on the robot only |
| Google client file (`client_secret*.json`) | Your laptop, outside the repo |
| Google token (`google_token.json`) | The robot and, if you keep it, your laptop. Never in the repo. |
| The robot's Google password | Only in your head or password manager |

The repository has a `.gitignore` file (a list of files that Git skips). It already blocks `google_token.json` and `client_secret*.json`. Still, check `git status` before every commit.

## You are done when

- The robot answers questions out loud.
- `/status` shows Gemini `errors: 0`.
- (If you did Part B) a test photo appears in the robot's Google Photos.

Next: [9. Make the app fit your phone](09-customise-for-your-phone.md).
