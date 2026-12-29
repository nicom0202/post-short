# First-run setup

Instructions for Claude. Do as much as you can yourself and guide the user through the
rest one step at a time, waiting for each to be done. Assume they aren't technical.
Never ask for a password, and never print the contents of the client file or token.

This must run on the user's own computer, because sign-in opens their browser. In a cloud
or web session, say so and stop.

## 1. uv
Check `uv --version`. If it's missing, ask before installing it: `brew install uv` if they
have Homebrew, otherwise the official installer at https://docs.astral.sh/uv/. It provides
Python and the script's other dependencies.

## 2. Google client file
Run `status`. If the client file is ready, skip to step 3.

Ask whether someone has given them a client file (a `.json`, often named
`client_secret_....json`).

**If yes:** ask where it is, then run `import-client '<file>'`.

**If no:** they create one. They click; you guide. Google's page names change, so go by
what they see:
1. At https://console.cloud.google.com, signed in to their Google account, create a project.
2. **APIs & Services > Library**: enable **YouTube Data API v3**.
3. **OAuth consent screen** (or Google Auth Platform): user type **External**, any app name,
   their email.
4. **Audience**: click **Publish app**. In Testing, sign-in expires every 7 days.
5. **Clients** (or Credentials): create an OAuth client of type **Desktop app** and
   download its JSON file.
6. Ask where it was saved, then run `import-client '<file>'`.

Quote the path as SKILL.md's Safety section says. If the script says the file doesn't point
to Google, stop and don't use it. After a successful import, remind the user to delete the
original from where it was downloaded; don't delete it yourself unless they ask.

## 3. Sign in
Tell the user first: a browser will open, they should choose the account and channel to
post to, and Google will warn that the app is unverified. That's expected for a private
tool. If they trust whoever made the client file, they click **Advanced**, continue, and
allow access, leaving every permission ticked. The skill
can only upload and view; it can't edit or delete videos.

When they're ready, run `login` in the background or with a timeout of at least 5 minutes.

## 4. Check
Run `status` and have the user confirm the channel name is right. Setup is done. If they
gave a video, carry on with posting it.
