# 8. Gemini and Google Photos

**Goal:** E2 can think and speak with Gemini, and can save photos to Google Photos in his own account.

Two separate things happen here. Do the first one before anything else works. The second one is optional.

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

**Gemini** is Google's AI. E2 uses it for four jobs.

| Job | Model used (when we built this) |
|---|---|
| Understand speech | `gemini-3.5-flash-lite` (audio in) |
| Look at the camera and think | `gemini-3.5-flash-lite` |
| Speak the answer | `gemini-3.1-flash-tts-preview`, voice "Kore" |

Model names change. If a model stops working, open <https://ai.google.dev/gemini-api/docs/models> and pick a current one. Then set `TONY_TEXT_MODEL` or `TONY_TTS_MODEL` ([chapter 7](07-e2-on-the-robot.md)).

### Get a key

1. Go to <https://aistudio.google.com> and sign in with the Google account that will own the key.
2. Open **Get API key** and create a key. Copy it once. **Treat it like a password.** Anyone who has it can spend your money.
3. Put it on the robot as shown in [chapter 7, step 1](07-e2-on-the-robot.md). Do not put it in any file that goes to GitHub.

### Turn on billing

The free tier is too small for talking. In our test it allowed only about **10 spoken answers a day** for the speech model, and the robot went silent after that. The error is "quota exceeded".

1. In AI Studio open **Billing** (or the Google Cloud console for the key's project).
2. Link a billing account to the project that owns the key.
3. Check that the project shows a paid tier.

A common mistake: you pay in one project, but the key belongs to another. The key's own project must be the one with billing. In AI Studio the key list shows each key's project.

### Check that it works

On the robot, say "Hello Hiwonder", wait for the chime, and ask a question. Or from the app type a message. Look at `http://<robot-ip>:9040/status`. The `gemini` section shows `calls` going up and `errors` staying at 0.

### Cost

Light use costs little. Each exchange is one speech-to-text call, and one text-to-speech call, and sometimes a picture. Watch the usage page in AI Studio for your first week. Keep an eye on it if you leave the robot listening in a busy room.

## Part B. Google Photos

E2 can take a photo when you ask, and he saves it to Google Photos. We gave him **his own Google account**, so your personal photos are never touched.

### What the permission allows

The only permission asked is **"Add to your Google Photos library"** (`photoslibrary.appendonly`). With it, the robot can add pictures. It cannot read, list or delete anything. You can remove its access at any time in the Google account's security settings.

### Step 1. An account for the robot

Make a new Google account just for the robot. Turn on 2-step verification. You will sign in with it once, on your laptop. **Never give anyone the password, and never give it to an AI assistant.** The next steps do not need the password to be shared.

Note: a Google account has 15 GB free for Gmail, Drive and Photos together. If it is full, uploads fail with "remaining storage is not enough".

### Step 2. A Cloud project and the API

1. Open <https://console.cloud.google.com> signed in as the robot's account.
2. Create a project, for example "E2 Photos".
3. Open **APIs and Services, Library**. Find **Photos Library API** and click **Enable**.
4. Open **Google Auth Platform** (or **OAuth consent screen**). Create the app: name "E2 Photos", user type **External**. Add the scope `.../auth/photoslibrary.appendonly`. Add the robot's account as a test user.
5. Open **Clients, Create client**. Choose **Desktop app**. Download the JSON file. Keep it **outside the repository**, for example in `~/.tonypi/google_client_secret.json`.

### Step 3. Sign in once

```bash
python -m pip install requests
python tools/google_signin.py ~/.tonypi/google_client_secret.json ~/.tonypi/google_token.json --no-browser
```

The script prints a link. Open it in a browser **where the robot's account is signed in**. Google shows "Google hasn't verified this app". That is normal for your own app. Click **Continue**. The page then says it is signed in. The script saves a **token**: a key that can only add photos, and can be revoked. It never sees a password.

### Step 4. Stop the token expiring after 7 days

An app in **Testing** mode gets tokens that expire after 7 days. Then uploads stop. To avoid it, open the consent screen settings and **publish the app to production**. Google asks for a home page and a privacy policy link. For a private robot, a page on your own GitHub repository is enough. Publishing your own small app does not make it public in any useful way: nobody can use it without your client ID and secret.

After you publish, **sign in again** (step 3) to get a new token.

### Step 5. Copy the token to the robot

```bash
bash tools/deploy_tony.sh --host pi@<robot-ip> --token ~/.tonypi/google_token.json
```

Then delete extra copies of the token from your laptop if you do not need them. The status page shows `"photos_signed_in": true`.

### Test it

Ask E2 to take a photo, or ask him to "remember this". Open <https://photos.google.com> as the robot's account and look for the picture. When an upload succeeds, E2 deletes his local copy.

## Keep secrets out of the repository

| Secret | Where it lives |
|---|---|
| Gemini API key | `/etc/tonypi/gemini.env` on the robot only |
| Google client file (`client_secret*.json`) | Your laptop, outside the repo |
| Google token (`google_token.json`) | The robot and, if you keep it, your laptop. Never in the repo. |
| The robot's Google password | Only in your head or password manager |

The repository's `.gitignore` already blocks `google_token.json` and `client_secret*.json`. Still check `git status` before every commit.

## You are done when

- The robot answers questions out loud.
- `/status` shows Gemini `errors: 0`.
- (If you did Part B) a test photo appears in the robot's Google Photos.

Next: [9. Make the app fit your phone](09-customise-for-your-phone.md).
