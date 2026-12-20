<!-- SPDX-FileCopyrightText: 2026 geisserml <geisserml@gmail.com> -->
<!-- SPDX-License-Identifier: CC-BY-4.0 -->

# Security

Please report security-relevant issues privately to the author via e-mail. The address is in the sources.
Kindly do not use the project's public bug tracker for security issues.
We do not accept incoming security reports through GitHub in any case, as it attracts disingenuous credit hunters and promptsplainers (we have no tolerance for these, and reserve the right to ignore and trash their spam outright).

Make sure your submission is in line with our [No AI policy](https://github.com/pypdfium2-team/pypdfium2/blob/f0f691d21bdeb75a367171e7279b72e152561ad9/README.md#no-ai-issues-and-prs).
That is, only purely human-written issue reports are accepted. AI(-'assisted') slop is prohibited and will be considered spam.
FWIW, it does not matter whatever tools you may have used to *discover* the issue, but your report and any code therein must be exclusively human, written from scratch without the influence of chatbots/LLMs.

Give us a fair amount of time to respond, and agree on disclosure with the project owner. Be constructive and factual. Do not ask for haste or excert pressure. Do not harass the maintainer.
Bear in mind that no cure should be worse than the disease, and that this is a volunteer open-source project without support or warranty. Check the project's license for details.

**Note that any dangers arising from untrusted / deliberately malicious input are out of scope and will not be considered a security issue with this project. Avoiding malicious input is your own responsibility, similar to how you have to avoid malicious software.**

Issues in dependencies *may* be considered out of scope as well, depending on what they are about.
To be clear, an actual supply chain attack would always be taken very seriously and is what we consider a real security issue, whereas a subtle memory bug or oversight in comparison would be barely a concern to us and much closer to a normal issue (given what was said about untrusted input above), even if it may have been assigned a shiny CVE.<br>
In particular, note that updating to the latest version of PDFium quickly may be infeasible, and trying to force through a hasty update might well do more harm than good. If you wish to use a newer / different version of PDFium, you're free to use our runtime sources with your own or system-provided builds.
This is also discussed in the project's [`README.md`](./README.md#dependents--supply-chain-considerations).

This security policy goes for all pypdfium2-team subprojects including `pypdfium2`, `gn-dist` and our `ctypesgen` fork.
