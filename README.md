# post-short

A Claude Code skill that uploads a finished video to your YouTube channel as a Short.
It asks you for every input, shows you everything before uploading, and never writes
titles, descriptions or tags for you.

## Install

Open Claude Code on your own computer (not a cloud or web session) and paste:

> Install the skill from https://github.com/nicom0202/post-short into ~/.claude/skills/post-short, then follow its SETUP.md with me.

Or install it yourself:

```sh
git clone https://github.com/nicom0202/post-short.git ~/.claude/skills/post-short
```

## Use

```
/post-short path/to/video.mp4
```

If the command doesn't appear, restart Claude Code. The first run connects your YouTube
channel. You need a Google OAuth client file: use one someone you trust gave you, or the
skill will guide you through creating one.

Your client file and sign-in stay on your computer in `~/.config/post-short/`. Never add
them to this repo.

## Update

```sh
git -C ~/.claude/skills/post-short pull
```
