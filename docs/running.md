# Running the booth

Type the commands in PowerShell, in the project folder.

## Start

1. Once per laptop: copy `.env.example` to `.env`, open it with `notepad .env`, and fill in the API key. You can also set a password for the organiser pages there.
2. Run `python app.py`. The booth opens in the browser at http://localhost:8000.
3. Keep the PowerShell window open. Closing it stops the app.

The organiser page is http://localhost:8000/organiser. If it asks for a login, leave the user name empty and type the password. The browser remembers the password until it is closed, so open this page in a private window and close that window when you finish.

If the app or laptop stops, start it again the same way. Sent reviews are kept, and unfinished speech to text continues.

## Back up every evening

1. Press Ctrl+C in the PowerShell window to stop the app.
2. Copy the whole `data` folder to the USB drive, into a new folder named with the date. It holds the database and all recordings.
3. Start the app again and check that the number of reviews is the same as before.

The `data` folder contains voices and names, so keep the USB drive safe. The `.env` file is not in the backup. Never copy it to a shared drive.

## Restore

1. Stop the app.
2. If the project has a `data` folder, rename it to `data-old`. Do not delete it.
3. Copy the `data` folder from the USB drive into the project folder.
4. Start the app and check the reviews on the organiser page.
