# Setup, done by the user in their own terminal

The Agent never runs any command or SQL on this page and never reads the
files it creates. When the user asks how to set up the skill, or a command
fails with HTTP 401, walk them through the relevant steps and let them run
everything themselves. The plugin's README has the same steps.

Placeholders: REF is the project ref, the 20 lower-case characters in
`https://REF.supabase.co`; PUBLISHABLE_KEY the project's publishable key,
which starts with `sb_publishable_`; AGENT_EMAIL and AGENT_UUID the email
address and user ID of the dedicated agent user; OWNER_UUID the user ID whose
rows and files the Agent may read; TABLE and KEY a table to allow and its
key column. The SQL below uses the example table
`public.brane_workbench_items` and the private bucket `project-files`; the
user adapts the names. Menu names in the Supabase dashboard come from its
documentation and may differ.

## 1. Check curl and python3

```sh
curl --version
command -v curl
python3 --version
```

The skill's commands need curl 7.87.0 or newer, and curl 8.4.0 or newer
stops oversized responses more reliably; the skill was written against curl
8.7.1. macOS includes curl at `/usr/bin/curl`. On Linux, some distributions
still ship an older curl. The routine in step 5 needs python3, and on Linux
also `secret-tool` (in Debian and Ubuntu, the package `libsecret-tools`)
with a running Secret Service keyring such as GNOME Keyring:

```sh
command -v secret-tool
```

Core's computer resource runs on macOS, Linux and Windows, but on Windows a
conversation may run only Windows PowerShell commands, each approved on its
own, not the `/usr/bin/env` commands this skill uses, so the skill cannot run
there.

## 2. Create a dedicated agent user

In the Supabase dashboard, in the project:

- under Authentication, Users, the user adds a user with its own email
  address and a long, unique password, confirms it automatically, and notes
  its user ID (AGENT_UUID). This is a user of the project, not a Supabase
  dashboard account;
- the user notes the project ref (REF) and, under Settings, API Keys, the
  publishable key (PUBLISHABLE_KEY). Never use a secret key
  (`sb_secret_...`) or the `service_role` key: they bypass row-level
  security.

A dedicated user lets the policies below say exactly what the Agent may do.
The user's own account would give the Agent everything that account can do
in the project, including through its app's policies. If the project
requires CAPTCHA, the routine in step 5 cannot sign in. Multi-factor sign-in
does not block it: the routine always signs in at the basic level (`aal1`).
Supabase's multi-factor guide uses row-level security policies to require
`aal2` and shows three restrictive ones without recommending any: they
require `aal2` from every user, from users created after a chosen date, or
only from users who have enrolled a factor. The first two also apply to the
agent user, a new user without a factor; only the third leaves it
unaffected. A policy that requires `aal2` from the agent user hides or
denies rows to it, and the step 7 check then prints `[]` or an error; the
user then either exempts the agent user in that policy or does not use this
skill.

## 3. Allow reads in the database

The user runs the SQL in this step in the dashboard's SQL Editor, after
reviewing it. It is an example, not a migration, and has not been run
against a live project. It fails rather than replacing objects that already
exist.

First the user checks what the table already allows, whether row-level
security is on (`relrowsecurity` must be `true`), and which policies of the
project already apply to every signed-in user:

```sql
select grantee, privilege_type
from information_schema.role_table_grants
where table_schema = 'public'
  and table_name = 'brane_workbench_items'
  and grantee in ('anon', 'authenticated');

select relrowsecurity
from pg_class
where oid = 'public.brane_workbench_items'::regclass;

select schemaname, tablename, policyname, cmd, permissive, roles
from pg_policies
where roles && array['authenticated', 'public']::name[]
  and schemaname not in ('auth', 'storage')
order by 1, 2;
```

If `relrowsecurity` is `false`, the user stops: everyone who can reach the
Data API with the project's publishable key can read the table, and every
policy below would do nothing. Turning row-level security on blocks every
access that no policy allows, so the user turns it on only after reviewing
their app's policies. The SQL below refuses to run while row-level security
is off for the table or for `storage.objects`. Tables created before
Supabase stopped exposing new tables to the Data API automatically may grant
every privilege to `anon` and `authenticated`. The restrictive policies
below still limit the agent user, but a column-level grant limits nothing
while the role holds table-wide `UPDATE`; revoking that can affect the
user's app, so they decide it themselves.

The agent user is an ordinary signed-in user, so every policy the last
query lists applies to it too, and so do the grants of any table without
row-level security. Permissive policies combine with OR: a table with a
broad policy for `authenticated` is readable or writable by the agent user
unless the user adds the same restrictive policies there. On this table and
in `storage.objects`, the restrictive policies below limit the agent user
whatever the other policies allow; the SQL changes nothing elsewhere.

The SQL has two parts. The user runs the once-per-project part once, even
if the Agent reads no files: its restrictive policies keep the agent user
out of every bucket and folder it does not name and stop it from uploading,
changing or deleting files. Then they run the once-per-table part for each
allowlisted table, with the table name changed; policy names need to be
unique only per table, so the same names work for every table.

```sql
-- Reviewed example, not a migration. Not run against a live project.
-- Once per project. Replace AGENT_UUID and OWNER_UUID; adapt the bucket.
begin;

do $$
begin
  if not (
    select relrowsecurity
    from pg_class
    where oid = 'storage.objects'::regclass
  ) then
    raise exception 'turn on row-level security for storage.objects first';
  end if;
end $$;

-- Files: the agent user reads the owner's folder of one private bucket.
create policy brane_agent_read_files
on storage.objects for select to authenticated
using (
  (select auth.uid()) = 'AGENT_UUID'::uuid
  and bucket_id = 'project-files'
  and (storage.foldername(name))[1] = 'OWNER_UUID'
);

create policy brane_agent_read_files_scope
on storage.objects as restrictive for select to authenticated
using (
  (select auth.uid()) is distinct from 'AGENT_UUID'::uuid
  or (
    bucket_id = 'project-files'
    and (storage.foldername(name))[1] = 'OWNER_UUID'
  )
);

-- The agent user never uploads, changes or deletes files.
create policy brane_agent_no_file_insert
on storage.objects as restrictive for insert to authenticated
with check ((select auth.uid()) is distinct from 'AGENT_UUID'::uuid);

create policy brane_agent_no_file_update
on storage.objects as restrictive for update to authenticated
using ((select auth.uid()) is distinct from 'AGENT_UUID'::uuid);

create policy brane_agent_no_file_delete
on storage.objects as restrictive for delete to authenticated
using ((select auth.uid()) is distinct from 'AGENT_UUID'::uuid);

commit;
```

```sql
-- Reviewed example, not a migration. Not run against a live project.
-- Once per table. Replace AGENT_UUID and OWNER_UUID; adapt the table name.
begin;

do $$
begin
  if not (
    select relrowsecurity
    from pg_class
    where oid = 'public.brane_workbench_items'::regclass
  ) then
    raise exception 'turn on row-level security for public.brane_workbench_items first';
  end if;
end $$;

grant usage on schema public to authenticated;
grant select on public.brane_workbench_items to authenticated;

-- The agent user may read the owner's rows, and no other rows.
create policy brane_agent_read
on public.brane_workbench_items for select to authenticated
using (
  (select auth.uid()) = 'AGENT_UUID'::uuid
  and owner_id = 'OWNER_UUID'::uuid
);

create policy brane_agent_read_scope
on public.brane_workbench_items as restrictive for select to authenticated
using (
  (select auth.uid()) is distinct from 'AGENT_UUID'::uuid
  or owner_id = 'OWNER_UUID'::uuid
);

-- The agent user never inserts, updates or deletes rows of this table.
create policy brane_agent_no_insert
on public.brane_workbench_items as restrictive for insert to authenticated
with check ((select auth.uid()) is distinct from 'AGENT_UUID'::uuid);

create policy brane_agent_no_update
on public.brane_workbench_items as restrictive for update to authenticated
using ((select auth.uid()) is distinct from 'AGENT_UUID'::uuid);

create policy brane_agent_no_delete
on public.brane_workbench_items as restrictive for delete to authenticated
using ((select auth.uid()) is distinct from 'AGENT_UUID'::uuid);

commit;
```

The table policies assume an owner column, here `owner_id`; a table without
one needs an equivalent row condition that the user writes and reviews.

The restrictive Storage scope must list every allowlisted bucket and folder
in one policy, for example `(bucket_id = 'a' and ...) or (bucket_id = 'b'
and ...)`: a second restrictive policy combines with AND and hides
everything. To add a bucket or folder later, the user drops
`brane_agent_read_files` and `brane_agent_read_files_scope` and creates them
again with the full list of allowed bucket and folder pairs. A bucket
allowlisted with `(root)` needs its folder condition removed. These
policies check the top-level folder name, case-sensitively; that check, not
the folder the Agent names, is the real folder boundary.

The bucket must be private: a public bucket stays public whatever these
policies say. Never fix a permission error by turning off row-level
security, granting all privileges, adding a `security definer` function,
making a bucket public or using a secret key.

## 4. Allow updates (optional)

Only for a table whose rows the Agent should change, and only after step 3.
The table needs a primary key that is truly unique and an integer revision
column; the editable columns are never key, revision, owner or permission
columns.

The update form needs PostgREST 12.2.0 or newer. Before enabling updates,
the user confirms the project's PostgREST version in the dashboard's
infrastructure settings, which list the service versions. On 12.0 and 12.1,
every update fails with `PGRST122`. Before 12.0, PostgREST ignores the
`Prefer:` limits, and only the statement trigger below and the key and
revision filters limit the change.

Then the user checks which columns signed-in users may already update and
which update policies the app already has:

```sql
select has_table_privilege('authenticated', 'public.brane_workbench_items', 'UPDATE');

select column_name
from information_schema.column_privileges
where table_schema = 'public'
  and table_name = 'brane_workbench_items'
  and grantee = 'authenticated'
  and privilege_type = 'UPDATE';

select policyname, permissive, roles, qual, with_check
from pg_policies
where schemaname = 'public'
  and tablename = 'brane_workbench_items'
  and cmd in ('UPDATE', 'ALL');
```

`true` from the first query means that `authenticated` already holds
table-wide `UPDATE`, so the column grant below limits nothing; the
editable-columns trigger below still limits the agent user. The grant
applies to every signed-in user, so every update policy of the app that the
last query lists then also covers these columns for the app's users. If
that is not acceptable, the user adds their own check, such as a
before-update trigger, so that only the agent user may change the newly
granted columns, or does not enable updates.

This SQL has two parts as well: the once-per-project part creates a private
schema with the trigger functions, and the once-per-table part, run for
each table set up for updates, grants the editable columns, replaces the
step 3 ban on updates and attaches the triggers. The user reviews and runs:

```sql
-- Reviewed example, not a migration. Not run against a live project.
-- Once per project. Replace AGENT_UUID.
begin;

create schema brane_agent_private;
-- Trigger functions need no EXECUTE grant for the roles whose updates fire
-- them, so no role but the owner may use this schema or its functions.
revoke all on schema brane_agent_private from public, anon, authenticated;

-- The server raises the revision on every update, by anyone. The trigger
-- names the revision column; a name the table lacks fails every update.
create function brane_agent_private.bump_revision()
returns trigger
language plpgsql
security invoker
set search_path = ''
as $$
begin
  if tg_nargs <> 1 or not (to_jsonb(old) ? tg_argv[0]) then
    raise exception 'the trigger must name the revision column';
  end if;
  new := jsonb_populate_record(new, jsonb_build_object(
    tg_argv[0], (to_jsonb(old) ->> tg_argv[0])::bigint + 1
  ));
  return new;
end;
$$;
revoke all on function brane_agent_private.bump_revision()
from public, anon, authenticated;

-- The agent user changes at most one row per request.
create function brane_agent_private.one_row_for_agent()
returns trigger
language plpgsql
security invoker
set search_path = ''
as $$
begin
  if (select auth.uid()) = 'AGENT_UUID'::uuid
     and (select count(*) from changed_rows) > 1 then
    raise exception 'the agent user may change only one row per request';
  end if;
  return null;
end;
$$;
revoke all on function brane_agent_private.one_row_for_agent()
from public, anon, authenticated;

-- The agent user changes no column but those its trigger names. Generated
-- columns are left out: a before-update trigger sees no new value for them.
create function brane_agent_private.editable_columns_only()
returns trigger
language plpgsql
security invoker
set search_path = ''
as $$
declare
  ignored text[];
begin
  if (select auth.uid()) is distinct from 'AGENT_UUID'::uuid then
    return new;
  end if;
  ignored := tg_argv || array(
    select attname::text
    from pg_catalog.pg_attribute
    where attrelid = tg_relid and attgenerated <> ''
  );
  if (to_jsonb(new) - ignored) is distinct from (to_jsonb(old) - ignored) then
    raise exception 'the agent user may change only the editable columns';
  end if;
  return new;
end;
$$;
revoke all on function brane_agent_private.editable_columns_only()
from public, anon, authenticated;

-- Used only by the optional expected-revision check below. Its trigger
-- names the revision column, as for bump_revision.
create function brane_agent_private.check_expected_revision()
returns trigger
language plpgsql
security invoker
set search_path = ''
as $$
begin
  if tg_nargs <> 1 or not (to_jsonb(old) ? tg_argv[0]) then
    raise exception 'the trigger must name the revision column';
  end if;
  if (select auth.uid()) = 'AGENT_UUID'::uuid
     and new.expected_revision
         is distinct from (to_jsonb(old) ->> tg_argv[0])::bigint then
    raise exception 'expected_revision must equal the current revision';
  end if;
  new.expected_revision := null;
  return new;
end;
$$;
revoke all on function brane_agent_private.check_expected_revision()
from public, anon, authenticated;

commit;
```

```sql
-- Reviewed example, not a migration. Not run against a live project.
-- Once per table. Replace AGENT_UUID and OWNER_UUID; adapt the table and
-- column names. A table without a revision column first needs:
-- alter table public.brane_workbench_items
--   add column revision bigint not null default 1 check (revision > 0);
begin;

do $$
begin
  if not (
    select relrowsecurity
    from pg_class
    where oid = 'public.brane_workbench_items'::regclass
  ) then
    raise exception 'turn on row-level security for public.brane_workbench_items first';
  end if;
end $$;

-- Lets every signed-in user's role update these columns; the policies and
-- triggers below limit the agent user, and the app's own policies limit
-- everyone else.
grant update (title, status, priority, notes)
on public.brane_workbench_items to authenticated;

-- Replace the step 3 ban with the owner's rows only.
drop policy brane_agent_no_update on public.brane_workbench_items;

create policy brane_agent_update_scope
on public.brane_workbench_items as restrictive for update to authenticated
using (
  (select auth.uid()) is distinct from 'AGENT_UUID'::uuid
  or owner_id = 'OWNER_UUID'::uuid
)
with check (
  (select auth.uid()) is distinct from 'AGENT_UUID'::uuid
  or owner_id = 'OWNER_UUID'::uuid
);

create policy brane_agent_update
on public.brane_workbench_items for update to authenticated
using (
  (select auth.uid()) = 'AGENT_UUID'::uuid
  and owner_id = 'OWNER_UUID'::uuid
)
with check (
  (select auth.uid()) = 'AGENT_UUID'::uuid
  and owner_id = 'OWNER_UUID'::uuid
);

-- The agent user changes only the allowlist's editable columns. List them,
-- then the revision column and expected_revision (the optional check).
create trigger brane_agent_a_editable_columns
before update on public.brane_workbench_items
for each row execute function brane_agent_private.editable_columns_only(
  'title', 'status', 'priority', 'notes', 'revision', 'expected_revision'
);

-- Name the allowlist's revision column.
create trigger brane_agent_revision_before_update
before update on public.brane_workbench_items
for each row execute function brane_agent_private.bump_revision('revision');

create trigger brane_agent_one_row_after_update
after update on public.brane_workbench_items
referencing new table as changed_rows
for each statement execute function brane_agent_private.one_row_for_agent();

commit;
```

The editable-columns trigger must list exactly the allowlist's `editable:`
columns, then the revision column and `expected_revision`. It leaves the
table's generated columns out of its comparison by itself: Postgres computes
them only after before-update triggers, so a trigger sees no new value for
them, and no update can write them directly. The revision trigger and the
optional check below name the allowlist's `revision:` column as their
argument, so the shared functions fit any revision column name. A name the
table lacks makes every update of that table fail, by anyone, until the
user creates the trigger again with the right name. Before-update triggers
run in the order of their names. If the app has its own
before-update trigger that sets other columns, such as an `updated_at`
timestamp, and its name sorts before `brane_agent_a_editable_columns`, every
update by the agent user fails; the user then gives the editable-columns
trigger a name that sorts first. If the table already has a trigger that
raises its revision on every update, the user leaves out that part. Turning
the trigger off, resetting revisions, or deleting a row and creating it
again with the same key breaks the revision check.

Optionally, the database itself can check the revision the Agent expects,
even if a request lacked the revision filter. The Agent then also sets the
`expected_revision` column in each update, and the allowlist names it
(step 8):

```sql
-- Optional. Reviewed example, not a migration. Not run against a live project.
-- Once per table, after the parts above; adapt the table and revision
-- column names.
begin;

do $$
begin
  if not (
    select relrowsecurity
    from pg_class
    where oid = 'public.brane_workbench_items'::regclass
  ) then
    raise exception 'turn on row-level security for public.brane_workbench_items first';
  end if;
end $$;

alter table public.brane_workbench_items add column expected_revision bigint;
grant update (expected_revision) on public.brane_workbench_items to authenticated;

create trigger brane_agent_expected_revision_before_update
before update on public.brane_workbench_items
for each row execute function brane_agent_private.check_expected_revision('revision');

commit;
```

## 5. Save the session routine

```sh
mkdir -p -m 700 ~/.config/brane-supabase
```

The user saves the program below, unchanged, as
`~/.config/brane-supabase/session.py`. It uses only Python's standard
library. If `command -v curl` printed a path other than `/usr/bin/curl`,
they change `CURL` at the top. The program:

- takes a lock, so that two sign-ins or refreshes never run at once;
- signs in with the password typed at a hidden prompt, or refreshes with
  the refresh token read from the keyring, sending either to the project's
  Auth API on curl's standard input, never in a command line;
- saves the new refresh token in the keyring at once, because Supabase
  accepts each refresh token only once; on macOS it gives the token to
  `/usr/bin/security` on standard input through its interactive mode, with
  an empty list of trusted apps, after deleting any older item when
  signing in, and on Linux to `secret-tool store`, which reads standard
  input;
- writes `~/.config/brane-supabase/REF.curl` with mode 600, replacing the
  old file in one step, with exactly the two header lines the skill needs;
- never prints a token or the password.

It has not been run against a live project.

```python
"""Sign in the Supabase agent user once, or refresh its session.

Saved by the user as ~/.config/brane-supabase/session.py and run only in
their own terminal; Branespace never runs it. It keeps the refresh token in
the keyring and writes ~/.config/brane-supabase/REF.curl with mode 600.
"""

import fcntl
import getpass
import json
import os
import re
import subprocess
import sys

CURL = "/usr/bin/curl"
SERVICE = "brane-supabase"
TOKEN = re.compile(r"[A-Za-z0-9._-]+")


def keyring_read(ref):
    if sys.platform == "darwin":
        command = ["/usr/bin/security", "find-generic-password",
                   "-s", SERVICE, "-a", ref, "-w"]
    else:
        command = ["secret-tool", "lookup", "service", SERVICE,
                   "account", ref]
    found = subprocess.run(command, capture_output=True, text=True)
    return found.stdout.strip() if found.returncode == 0 else ""


def keyring_write(ref, token, replace):
    if sys.platform == "darwin":
        if replace:
            subprocess.run(["/usr/bin/security", "delete-generic-password",
                            "-s", SERVICE, "-a", ref],
                           capture_output=True, text=True)
        line = (f'add-generic-password -U -T "" -s {SERVICE} -a {ref} '
                f"-w {token}\n")
        subprocess.run(["/usr/bin/security", "-i"], input=line,
                       capture_output=True, text=True)
    else:
        subprocess.run(["secret-tool", "store", "--label=" + SERVICE,
                        "service", SERVICE, "account", ref],
                       input=token, capture_output=True, text=True)
    if keyring_read(ref) != token:
        sys.exit("The new refresh token was not saved; sign in again.")


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    if mode not in ("sign-in", "refresh") or (
            len(sys.argv) != (5 if mode == "sign-in" else 4)):
        sys.exit("Use: session.py sign-in REF KEY EMAIL, or refresh REF KEY")
    ref, key = sys.argv[2:4]
    if not re.fullmatch(r"[a-z0-9]{20}", ref):
        sys.exit("REF must be the 20-character project ref.")
    if not re.fullmatch(r"sb_publishable_[A-Za-z0-9_-]+", key):
        sys.exit("KEY must be the publishable key, never a secret key.")
    folder = os.path.expanduser("~/.config/brane-supabase")
    os.makedirs(folder, mode=0o700, exist_ok=True)
    os.chmod(folder, 0o700)
    with open(os.path.join(folder, ref + ".lock"), "w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            sys.exit("Another sign-in or refresh is running.")
        if mode == "sign-in":
            email = sys.argv[4]
            password = getpass.getpass(f"Password of {email}: ")
            body = {"email": email, "password": password}
        else:
            body = {"refresh_token": keyring_read(ref)}
            if not body["refresh_token"]:
                sys.exit("No saved sign-in for this project; sign in first.")
        grant = "password" if mode == "sign-in" else "refresh_token"
        reply = subprocess.run(
            [CURL, "-q", "--proto", "=https", "--proto-redir", "=https",
             "--max-redirs", "0", "-sS", "--fail-with-body",
             "--max-time", "60", "-H", "apikey: " + key, "--json", "@-",
             f"https://{ref}.supabase.co/auth/v1/token?grant_type={grant}"],
            input=json.dumps(body), capture_output=True, text=True)
        if reply.returncode != 0:
            sys.exit(f"No new session (curl exit {reply.returncode}): "
                     f"{reply.stderr.strip()}. After a failed refresh, "
                     "sign in again instead of repeating it.")
        session = json.loads(reply.stdout)
        access = session.get("access_token", "")
        refresh = session.get("refresh_token", "")
        if not (TOKEN.fullmatch(access) and TOKEN.fullmatch(refresh)):
            sys.exit("Unexpected reply; nothing was written. Sign in again.")
        keyring_write(ref, refresh, mode == "sign-in")
        path = os.path.join(folder, ref + ".curl")
        handle = os.open(path + ".new",
                         os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        os.fchmod(handle, 0o600)
        with os.fdopen(handle, "w") as config:
            config.write(f'header = "apikey: {key}"\n'
                         f'header = "Authorization: Bearer {access}"\n')
        os.replace(path + ".new", path)
        minutes = int(session.get("expires_in", 3600)) // 60
        print(f"Wrote {path}; the sign-in lasts about {minutes} minutes.")


main()
```

The publishable key appears in the command line and the shell history; that
is fine, because Supabase intends it to be public.

On macOS, the item trusts no app, so macOS shows a Keychain dialog for each
read: two per refresh (the read before curl and the read-back check) and
one per sign-in (the read-back check). It may also ask when the routine
replaces or deletes the item. The user clicks Allow, never Always Allow,
and denies any `brane-supabase` Keychain prompt that their own sign-in or
refresh did not just cause. Whether `security` accepts the empty list in
its interactive mode and whether the dialog appears are not verified. On
Linux, the Secret Service keyring must be unlocked in the user's session,
and then any process in that session can read the item without a prompt;
there the only guard is the approval of each command, so the user denies
any `secret-tool` command.

## 6. Sign in once

```sh
python3 ~/.config/brane-supabase/session.py sign-in REF PUBLISHABLE_KEY AGENT_EMAIL
```

The user types the agent user's password at the hidden prompt, never into a
conversation or a command line. HTTP 400 here usually means a wrong email
address or password.

## 7. Check it

```sh
ls -ld ~/.config/brane-supabase ~/.config/brane-supabase/REF.curl
curl -q --proto '=https' --proto-redir '=https' --max-redirs 0 -sS --fail-with-body --max-time 60 --max-filesize 700000 -K ~/.config/brane-supabase/REF.curl -G --url-query select=KEY --url-query limit=1 https://REF.supabase.co/rest/v1/TABLE
```

The folder must show `drwx------` and the file `-rw-------`. The curl line,
with REF, KEY and TABLE replaced, prints a JSON array with at most one row
that the agent user can see; `[]` means that it sees none, which can also
come from a policy that requires `aal2` (step 2). The quotes around
`=https` are needed because zsh, the default shell on macOS, reads a word
that starts with `=` as a command lookup. The `.curl` file holds a live
token, so it is never pasted into a conversation.

## 8. Tell the Agent the allowlist

The Agent works only with what the user names in a message in this form,
which they keep in their own notes and send at the start of each
conversation:

```text
Supabase allowlist
project: abcdefghijklmnopqrst
curl: /usr/bin/curl
config: /Users/alice/.config/brane-supabase/abcdefghijklmnopqrst.curl
table: brane_workbench_items
schema: public
columns: id, owner_id, title, status, priority, notes, revision
key: id
editable: title, status, priority, notes
revision: revision
bucket: project-files
folders: 2b9a6a3e-8b0a-4c39-9b1e-0f2f3c4d5e6f
```

- `project` is REF.
- `curl` is the output of `command -v curl`. The skill refuses a curl under
  `/tmp`, `/private`, `/var`, `/dev`, `/Volumes`, `/System/Volumes`, `/media`,
  `/run/media`, `/run/lock`, `/run/shm`, `/Users/Shared`, `/Library/Caches`,
  `/Library/AppStore` or a top-level folder whose name starts with a dot, such
  as `/.vol`, which other accounts or removable disks can fill or which lead
  into such folders.
- `config` is the full path of the `.curl` file in the user's home folder,
  without `~`: `/Users/NAME/.config/brane-supabase/REF.curl` on macOS, or
  `/home/NAME/.config/brane-supabase/REF.curl` on Linux, so that the approval
  dialog shows the real file. The skill accepts no other place.
- One `table:` block per table: `schema` (`public` when left out),
  `columns` the Agent may read, and `key` the primary-key columns in order.
  A schema other than `public` must also be listed in the project's Data
  API exposed schemas (the dashboard's API settings); otherwise PostgREST
  answers HTTP 406 with `PGRST106`.
- Only for a table set up in step 4: `editable` (the columns the Agent may
  change), `revision` (the revision column, the name its step 4 triggers
  take) and, with the optional check, `expected: expected_revision`.
- One `bucket:` block per bucket: `folders` the Agent may list and read,
  with subfolders, or `(root)` for the whole bucket.

The Agent restates the `curl` and `config` paths in its replies, so that later
turns of a long conversation still have them, but takes the rest of the
allowlist only from the user's own message, and asks for this message again
when it no longer sees it.

## Before each working session

```sh
python3 ~/.config/brane-supabase/session.py refresh REF PUBLISHABLE_KEY
```

The access token lasts about an hour (the project's JWT expiry, 3,600
seconds by default), so the user runs this before each working session and
again when the Agent reports HTTP 401. The routine refuses to run twice at
once. If a refresh fails, the user signs in again (step 6) instead of
repeating it: Supabase accepts each refresh token only once, and using one
again after a short window ends the session. Never raise the project's JWT
expiry, create long-lived tokens or give the Agent a secret key instead.

## Removing access

- Delete the agent user in the dashboard under Authentication, Users, or
  remove its policies. Access tokens already issued stay valid until they
  expire, about an hour by default; signing out does not end them sooner.
- Remove the saved refresh token and the `.curl` file. On macOS:

  ```sh
  security delete-generic-password -s brane-supabase -a REF
  rm ~/.config/brane-supabase/REF.curl
  ```

  On Linux:

  ```sh
  secret-tool clear service brane-supabase account REF
  rm ~/.config/brane-supabase/REF.curl
  ```
