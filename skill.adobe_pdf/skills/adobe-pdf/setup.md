# Setup, done by the user in their own terminal

The Agent never runs any command on this page. When the user asks how to set
up the skill, or a command fails because of Python, the credential file or
the region, walk them through the relevant steps and let them run the
commands themselves. The plugin's README has the same steps.

## 1. Check Python

The script needs `/usr/bin/python3`, version 3.9 or later, and no other
software:

```sh
/usr/bin/python3 --version
```

On macOS, `/usr/bin/python3` comes with Apple's Command Line Tools. If the
command offers to install them, or says they are missing, install them:

```sh
xcode-select --install
```

On Linux, `/usr/bin/python3` is the distribution's Python; if it is missing,
install the distribution's python3 package.

## 2. Create Adobe PDF Services credentials

Sign in to Adobe with a personal account and open the PDF Services API
Getting Started page:
<https://developer.adobe.com/document-services/docs/overview/pdf-services-api/gettingstarted>.
Its credential onboarding creates Free Tier credentials (500 Document
Transactions a month, no credit card) and downloads a file named
`pdfservices-api-credentials.json`. If another Adobe flow gave you a ZIP that
contains this file, take the JSON file out. The skill needs no Adobe SDK and
no samples.

The file holds the client secret. Never attach it to a conversation and never
paste its contents into a message.

## 3. Store the file privately

Keep the file in a private folder outside every Branespace home, outside the
conversation, and outside synced folders such as iCloud Drive, Dropbox or
OneDrive:

```sh
mkdir -p -m 700 ~/.config/branespace-adobe-pdf
mv ~/Downloads/pdfservices-api-credentials.json ~/.config/branespace-adobe-pdf/
chmod 600 ~/.config/branespace-adobe-pdf/pdfservices-api-credentials.json
```

If the file came in a ZIP, delete the ZIP too, because it also holds the
secret (use its real name):

```sh
rm ~/Downloads/PDFServicesSDK-credentials.zip
```

The script accepts the file only if it is a regular file (not a link) owned
by the user, with mode 0600 or 0400, in a folder that no other account can
write. The user later gives the Agent the file's location, never its
contents. The Agent restates that location, and the region of step 4, in its
replies, so that later turns of a long conversation still have them, and
asks for them again when it no longer sees them. If the contents ever went
into a message, rotate the secret in the Adobe Developer Console at once (see
below).

## 4. Choose a region

Every job uploads the PDF to Adobe in one region: `us` (United States) or
`eu` (Europe). Adobe documents regional processing for paid plans; use `us`
for Free Tier credentials until you have checked that `eu` works for yours.
The region is an endpoint choice, not a data residency guarantee.

## 5. Check the credential (optional)

From the plugin's source folder, in your own terminal:

```sh
/usr/bin/python3 -I -B skills/adobe-pdf/adobe_pdf.py check --credentials=~/.config/branespace-adobe-pdf/pdfservices-api-credentials.json --region=us
```

This requests a token only: no document is sent and no Document Transaction
is used. The last line contains `"ok": true` and `"exit": 0` when the
credential works. If it exits with code 2 and `unexpected_environment`, it
names a variable your shell sets, such as `SSL_CERT_FILE` or
`DEVELOPER_DIR`; run it again in a shell without that variable, for example
with `env -u NAME` in front. Proxy settings are ignored, not refused.

## Opening your results

Results are saved in the AdobePDF state folder. On macOS, `~/Library` is
hidden in Finder: use Go, Go to Folder, or:

```sh
open ~/Library/Application\ Support/Branespace/AdobePDF/results
```

On Linux:

```sh
xdg-open ~/.local/share/branespace/adobepdf/results
```

## Rotating the credential

In the Adobe Developer Console, open the project that holds the PDF Services
credential and generate a new client secret or a new credential. Replace the
file from step 3 with the new download, keeping the same name and mode, and
delete the old file. Do this at once if the secret was ever pasted or
attached anywhere.

## Removing everything

Delete the credential file from step 3, then the AdobePDF state folder with
its receipts and results. Deleting receipts removes the protection against
submitting the same job twice; it does not make a repeat safe. Adobe deletes
any temporary copies left at Adobe within 24 hours. To stop the Agent from
using the skill, disable the plugin in Branespace.
