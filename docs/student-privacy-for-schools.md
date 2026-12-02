# How Solveki Protects Student Privacy

*For school IT and data-privacy staff reviewing Solveki for classroom use.*

Solveki is a math-practice web app. Students sign in with Google and work
through short daily sets of generated math problems. Teachers create classes,
set assignments, and see which students are on track and which need help.

This document explains:

- what student data Solveki handles and who can see it;
- how sign-in works;
- how the service limits what its own operators can access;
- what is already in place and what is still being built.

## Summary

- **Sign-in is through Google, and Solveki gets no access to the Google
  account.** Solveki never sees the student's Google password. It isn't
  allowed to read their email, Drive, Classroom or any other Google data, and
  it keeps no Google token that could be used later.
- **Only a student's own teachers see who they are.** A teacher sees a student
  only after the student joins that teacher's class with a class code.
  Students can't see each other's data.
- **The people who run Solveki are kept away from student identities.** Under
  the current design (live since November 30, 2026), Solveki stores no student email. The student's name is
  stored encrypted, with a key the operators can't read. Any operator access to
  a student's identity requires a written reason and leaves a permanent audit
  record.
- **No advertising, no analytics or tracking scripts, and no sale or sharing of
  student data.**

## What is in place today, and what is planned

Being clear about timing matters, so this table separates the two. The
privacy design described here went live on November 30, 2026. "Planned" items
are not yet in effect.

| Protection | Status |
| --- | --- |
| Google sign-in with no access to the Google account and no stored Google token | **In place** |
| Teachers see only students enrolled in their own classes | **In place** |
| A student can't change their account into a teacher account | **In place** |
| All traffic encrypted (HTTPS), including between the app and its database | **In place** |
| A user can delete their account, which deletes their data | **In place** |
| No ads, analytics or third-party tracking scripts | **In place** |
| Student email address not stored | **In place.** Only a scrambled (keyed-hash) form is kept, for audited support lookups. Teachers never see it |
| Student name stored only in encrypted form | **In place.** Database copies made before November 30, 2026 still hold the old unencrypted names. Deleting them is planned |
| Operators can't read names without leaving an audit record | **In place** for the live database. Older copies remain until they're deleted (above) |
| Permanent, tamper-resistant audit log of every operator access | **In place.** A locked log bucket keeps every record for 400 days |

This document will be updated as each planned item goes live.

## What data Solveki handles

**What the student provides:**
- the name their teacher knows them by, typed by the student at sign-up;
- their role (student);
- the class codes they enter to join classes.

**What is created as they use Solveki:**
- the topics they practice;
- their answers and whether each was right;
- time spent per problem;
- their practice calendar and progress on teacher assignments.

**What Solveki receives from Google at sign-in:**
- a permanent account identifier;
- the email address, name and profile picture.

Only a scrambled (keyed-hash) form of the account
identifier is kept. The email, Google name and picture are discarded at
sign-in.

**What Solveki does not collect:** home addresses, phone numbers, birth dates,
photos, location, contacts, or anything from the student's Google account
beyond sign-in.

The "Report issue" button lets a student flag a math problem they think is
wrong, with an optional comment. The comment box asks students not to include personal information.

## How sign-in works

Solveki uses Google's standard "Sign in with Google" button.

1. The student clicks the button, and the **browser** shows a list of the
   Google accounts signed in on that device. If they aren't signed in, Google
   shows its own sign-in page.
2. The first time, the student is asked to agree to share their name, email
   and profile picture with Solveki. This is Google's standard sign-in consent;
   no other permission is requested.
3. Google gives the browser a signed, short-lived (about one hour) proof of
   identity, which the browser passes to Solveki.
4. Solveki checks Google's signature on that proof, signs the student in, and
   from then on uses its own session cookie. The cookie is not readable by
   page scripts and is sent only over HTTPS.

This is sign-in only. Solveki does **not** ask for or receive any token that
would let it act on the student's Google account, and it never contacts Google
about the student after sign-in. The proof of identity is checked once and
then thrown away; it is never stored or logged.

## Who can see a student's information

| Who | What they can see |
| --- | --- |
| The student | Their own practice, progress and settings |
| Their teachers | For each class the student joined: the student's name, practice activity, accuracy, assignment progress and which topics they find hard. This is what lets a teacher spot who needs help |
| Other teachers | Nothing. A teacher can't open a student who isn't in one of their classes |
| Other students | Nothing |
| Solveki operators | Practice data under an internal number, but no name or email. Seeing a name requires the audited break-glass process below |

The student controls enrollment by entering a class code. A teacher can remove
a student from a class.

## How Solveki limits its own operators' access

A school is right to ask what the people running a service can see. The
design makes student identities hard for operators to reach, and impossible to
reach without a record. *Everything in this section has been in effect since
November 30, 2026, except for database copies made before that date (see the
status table above).*

- **No email is stored.** There's nothing to search by.
- **The name is stored encrypted.** It's encrypted with a key held in Google
  Cloud's Key Management Service (Cloud KMS). The key itself can't be
  downloaded or viewed by anyone, operators included. Only the running Solveki
  service is allowed to use it. Database copies, backups and the admin
  screens show only scrambled text.
- **Names are decrypted at the moment of need, for authorized viewers only.**
  That means the student or their teachers, and one place in the code is
  responsible for checking this every time.
- **Operator access is a deliberate, recorded act.** If an operator truly needs
  a student's identity, such as for a deletion request or a safety concern, they
  must run a special procedure that:
  - refuses to run without a written reason;
  - records who ran it, when, which student, and why;
  - reveals only the one student asked about.
- **Ways around this are recorded too.** In principle, an operator could try to
  give themselves permission to use the key, or change the service's code.
  Google Cloud records every such action in audit logs that operators can't
  edit or delete. Alerts on these events go to an address the operator
  doesn't control alone.

When a student or school reports a problem, support works from a **Support ID**
(an internal number shown on the student's Settings page and to their teacher),
not from a name or email.

**What this does not promise.** No online service can make operator access
technically impossible: whoever runs the servers can, in the end, change the
software. What Solveki commits to is that every route to a student's identity is
recorded in logs the operator can't erase, and that routine operation never
needs that access.

## Where the data lives

| Provider | Role | What it handles |
| --- | --- | --- |
| Google Cloud (Cloud Run, us-central1, USA) | Runs the Solveki service. Also holds the encryption key and audit logs | Requests to the service. Standard request logs (time, page requested, IP address) |
| Neon | Managed PostgreSQL database | Account and practice data. Names are encrypted before they reach it |
| Vercel | Delivers the app's web pages | Standard request logs (time, page requested, IP address) |
| Google Identity Services | Sign-in only | The sign-in step described above |

Solveki's own application logs identify users only by internal number, never by
name or email.

Practice cards may include a "Learn more" link to a free external lesson
(Khan Academy). That site is opened only if the student clicks the link.

## Deleting data

- A student or teacher can delete their account from the Settings page. This
  permanently deletes their account and all their practice, class and
  assignment data from the live database.
- The database provider keeps a short restore history for disaster recovery,
  so deleted data is removed from it after that window passes.
- A school can request deletion of its students' data through the contact
  below.
- When a teacher deletes their account, their classes and assignments are
  deleted. Their students' own accounts and practice history remain theirs.

## Questions

<!-- TODO: add the privacy/support contact address before sharing this document. -->

For questions about this document, a data-deletion request, or to report a
privacy concern, contact the Solveki team.
