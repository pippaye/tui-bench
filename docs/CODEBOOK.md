# TUIBench Taxonomy Codebook v2

| | |
|---|---|
| Version | v2 |
| Status | Final draft, ready to freeze |
| Frozen on | Recorded in `PROTOCOL.md` at freeze |
| SHA-256 | Recorded in `PROTOCOL.md` at freeze (computed over this file; a file cannot contain its own hash) |
| Editors | two original coders, one adjudicator |

**Conventions.** Leaf names must be written exactly as they appear in the structure tables (B.1, C.1). `[v1]` marks a definition carried over from the v1 codebook. Rule IDs `S-B*` (symptom boundaries, B.4) and `R-B*` (root-cause boundaries, C.5) are cross-referenced throughout. Every issue cited in this codebook belongs to the dev subset listed in Appendix A.

**How to use this codebook.** Read Part A once. Then, for every packet:
1. Read the issue report and issue discussion (packet §§1–2) and code the **symptom** using B.2, checking B.3/B.4 when two leaves compete.
2. From the same sections only, code the six **specification fields** (A.4).
3. Read the fix PR, fix patch, test patch, and fail-to-pass tests (packet §§3–6) and code the **root cause** using C.2–C.3, checking C.4/C.5 when two leaves compete.

---

## Part A. How to code

### A.1 Unit of analysis

One benchmark instance is one issue report together with its fix: one coding packet and one row of the coding sheet. Each instance receives:

| Field | Cardinality |
|---|---|
| Symptom leaf | exactly one |
| Root-cause leaf | exactly one (primary) |
| Secondary root-cause leaf | optional, at most one (A.3) |
| Specification fields | six, each `yes` / `partial` / `no` (A.4) |

- Code **leaves only**. Each leaf belongs to one domain, so the domain follows from the leaf.
- Code **the packet's issue only**. If the linked PR also fixes other issues, or the discussion mentions related issues, ignore them except as context for this issue.
- The two dimensions are coded **independently**. There is no fixed mapping from symptom leaves to root-cause leaves: any symptom can arise from any root cause.

### A.2 What the two dimensions mean

- **Symptom**: what the user observes. Code the failure as it is experienced at the terminal, not the mechanism behind it. A wrong value in a status line is a state-display symptom even if the fix is in a parser. [v1] Mechanism evidence (patch, maintainer diagnosis) may confirm *what* was observed, but it must not change the symptom leaf.
- **Root cause**: the *first semantic failure* (defined below) that explains the symptom. Do not code the final visual manifestation. If correct rendering of stale state produces the symptom, the root cause is in state, not in rendering. [v1]

**First-semantic-failure principle.**

- *Intended behaviour* is the behaviour stated or unambiguously implied by the issue report and its reproduction context. If the reporter and the maintainers disagree about what is intended, the behaviour implemented by the merged fix is the intended behaviour.
- The *first semantic failure* is the earliest point in the causal chain (C.2) where the implementation stops representing or performing the intended behaviour, and which explains the reported symptom.
- Equivalently: it is the earliest violated invariant such that, if it alone held, every later stage would produce the intended behaviour.
- Trace only as far upstream as the evidence supports. If the PR and patch identify no earlier failure, the first semantic failure is the one the patch repairs.
- The location of the patch is evidence, not the definition. A fix may be applied downstream of the failure (for example a guard or a clamp). Classify the failed invariant, not the file that was edited.

### A.3 Evidence and its priority

| Question | Primary evidence | Secondary evidence |
|---|---|---|
| Symptom | issue title and body; reporter's screenshots / recordings (packet §1) | maintainer comments that restate the problem (§2); the PR's restatement of the problem (§3) |
| Root cause | fix patch and PR description (§§3–4) | review discussion, test patch, fail-to-pass test names (§§3, 5, 6); issue discussion (§2) |
| Specification fields | issue report and issue discussion only (§§1–2) | none |

**Conflict rules.**

- **Several visible effects**: code the dominant complaint, judged first from the issue title, then the body, then the fix rationale. [v1]
- **Maintainer's diagnosis contradicts the reporter**:
  - For the symptom, the reporter's observation wins; use a maintainer restatement only when it describes the same observation more precisely.
  - For the root cause, the merged patch and PR rationale win over hypotheses in the issue thread, including the reporter's "suspected root cause".
  - If the PR description contradicts the patch, the patch wins.
- **PR fixes more than the issue**: consider only the part of the patch needed to fix the packet's issue. Ignore fixes for other issues, refactoring, compatibility hardening, tests, and cleanup unless they are needed for the reported fix.
- **Patch touches several mechanisms**:
  - If the changes are successive steps in one causal chain, code the earliest failed step that explains the symptom.
  - If they repair independent failures, code the one exercised by the reporter's reproduction. If more than one is, code the one that comes first in the C.2 chain.
  - The number of files or hunks changed is never a criterion.
- **Secondary root cause**: record one only when both conditions hold:
  - (a) two leaves are each independently necessary for the symptom, so the symptom would not occur without either failure;
  - (b) the ordered procedure (C.3) cannot reduce the case to one of them.

  The primary leaf is the one reached first in C.3. Do not add a secondary leaf because the patch touches several layers, adds defensive hardening, or repairs an alternative cause that alone would also produce the symptom (R-B16).
- **Issues not in English**: the fix PR usually restates the problem in English. Use it to confirm what the reporter observed (secondary evidence for the symptom).
- **No leaf fits**: choose the closest leaf and write `NO_FIT:` with a short description in `notes`. Never invent a leaf.
- **Thin evidence** (empty issue body, unhelpful PR): code from what the packet contains, and note the limitation in `notes`.

### A.4 Specification fields

Judge these from the **issue report and issue discussion only** (packet §§1–2: what a repair agent is given), never from the PR, patch, or tests.

- Comments in the issue thread count, including maintainer comments.
- Unfilled template text (for example "If using the CLI, attach …") does not count.
- An embedded or linked image or video counts as present without opening it.
- Do not follow links to other issues.
- Judge each field independently of the others.

| Field | `yes` | `partial` | `no` |
|---|---|---|---|
| `spec_repro_steps` | concrete steps a reader could follow to trigger the failure | some trigger context (e.g. "when resizing") but not followable steps | none |
| `spec_expected_behavior` | the correct behaviour is stated or unambiguously implied | only "should not happen" / "should work" | none |
| `spec_acceptance_criteria` | a checkable condition for "fixed" (exact output, value, key effect) | a vague condition | none |
| `spec_error_message` | verbatim error, panic, stack trace or log line | paraphrased error | none |
| `spec_visual_evidence` | screenshot, recording, or pasted screen dump | textual description of the screen only | none |
| `spec_names_code_location` | names a file, function, component or commit | names a feature/area only | none |

**Borderline `partial` cases (dev subset).**

| Field | Example | Why `partial` |
|---|---|---|
| `spec_repro_steps` | `asheshgoplani/agent-deck#564` | Names the screen ("setup guide") and the key (Esc) but not how to reach the screen or which step it is on. Compare `darrenburns/posting#308` (`yes`): numbered steps from request to copy. |
| `spec_expected_behavior` | `esengine/DeepSeek-Reasonix#1714` | The report only implies that the flickering should not happen. Compare `neovim/neovim#28549` (`yes`): its wording is also "should never …", but the report pastes the screen it expects. |
| `spec_acceptance_criteria` | `esengine/DeepSeek-Reasonix#1597` | The only condition for "fixed" is that typing should feel less delayed, which gives no checkable threshold. Compare `darrenburns/posting#308` (`yes`): the copied text must include the character under the cursor. |
| `spec_error_message` | `neovim/neovim#7164` | Mentions "an ocean of not modifiable errors" without quoting the message. Compare `dlvhdr/gh-dash#795` (`yes`): the panic text is quoted verbatim. |
| `spec_visual_evidence` | `asheshgoplani/agent-deck#607` | Gives a detailed textual description of offset/duplicated rows but no screenshot, recording, or screen dump. Compare `asheshgoplani/agent-deck#604` (`yes`): a linked recording. |
| `spec_names_code_location` | `neovim/neovim#25697` | The thread names the `'inccommand'` option, which is a user-facing feature, not a file or function. Compare `esengine/DeepSeek-Reasonix#373` (`yes`): it names `src/cli/ui/key-normalize.ts:30`. |

---

## Part B. Symptom taxonomy

### B.1 Structure

| Domain | Leaves |
|---|---|
| Rendering Failures | Screen Corruption; Duplicate Content; Missing Content; Layout Error; Highlighting Error; Redraw Flicker; Cursor Misplacement |
| Interaction Failures | Input Failure; Navigation Failure; Interaction Flow Disruption |
| State Display Failures | Outdated Display; Incorrect Displayed Value |
| Process Failures | Session Crash; Performance Degradation; Text Encoding Failure |

### B.2 Decision procedure

Identify the dominant complaint (A.3). Then answer the questions in order and stop at the first `yes`. Base every answer on what is observable at the terminal (A.2).

**1. Process Failures**

1. Did the program terminate or abort (panic, uncaught exception, fatal error, unexpected exit)? → **Session Crash**
2. Is the primary complaint slowness: input or update latency, rising CPU or memory use, or a whole application that freezes while its process stays alive? → **Performance Degradation**
   - If the primary complaint is visible flashing or repainting, answer `no` (S-B5).
   - If only one workflow stalls while the rest of the UI still responds, answer `no` (S-B10).
3. Are *particular characters* corrupted, replaced (mojibake), given the wrong cell width, or impossible to enter or display as text, while other characters behave normally? → **Text Encoding Failure**
   - If a key combination, shortcut, or command key fails rather than a character, answer `no` (S-B7).

**2. Interaction Failures**

4. Did scrolling, paging, the viewport position, or movement of a selection through a list or content go wrong? This includes failing to move, drifting, landing on the wrong item or position, and moving without being asked. → **Navigation Failure**
   - Where the text cursor sits inside an input field is Cursor Misplacement, not navigation (S-B9).
5. Did a key, key combination, mouse click, or paste have no effect, or trigger a different action than intended (e.g. a shortcut fires instead of text entry)? → **Input Failure**
   - If the action runs but its result is incomplete in content, answer `no` and continue to Rendering (S-B1).
   - If the action takes effect but leaves the application in the wrong mode or derails later steps, answer `no` (S-B3).
6. Did a multi-step interaction, mode transition, dialog, or command flow stall, loop, enter an unintended mode, or finish without its required outcome or feedback? → **Interaction Flow Disruption**

**3. State Display Failures.** Applies only to displayed *values and content*: numbers, statuses, labels, identities, progress indicators, field contents. Cursor position, highlighting, and layout are never State Display failures; for those, continue to Rendering.

7. Does an element that existed before an event keep showing pre-event content because it was not refreshed, cleared, reset, or advanced? This includes a reused dialog or field that reopens with leftover content. → **Outdated Display**
   - If an old frame and a new frame are both visible, continue to Rendering (S-B6).
8. Is a displayed value semantically wrong even where it is freshly produced? Signs: elements created after the event carry the wrong value, the value never matched the state, or two displays of the same quantity disagree. → **Incorrect Displayed Value**

**4. Rendering Failures**

9. Does the screen visibly flash, flicker, jitter, or bounce during updates? → **Redraw Flicker**
10. Is a recognizable UI element (row, input box, toolbar, status line, frame) drawn more than once, including drawn in place of the content that belongs there? → **Duplicate Content**
11. Is the screen damaged: garbage text, raw control sequences, ghost or residual rows, or content spilling across a pane boundary? → **Screen Corruption**
12. Is expected content absent or cut off, on screen or in text the UI produces (e.g. copied text)? → **Missing Content**
13. Is the text cursor at the wrong position, or hidden or shown when it should not be? → **Cursor Misplacement**
14. Is only colour, emphasis, or highlight scope wrong, with geometry intact? → **Highlighting Error**
15. Otherwise, is the spacing, alignment, wrapping, indentation, or block structure of intact content wrong? → **Layout Error**

If no question fits, choose the closest leaf and write `NO_FIT:` in `notes` (A.3).

### B.3 Leaf definitions

#### Rendering Failures

##### Screen Corruption
- **Definition** [v1]: Visible screen damage such as ghost rows, garbage text, boundary leaks, or control sequences rendered as text.
- **Includes**: terminal escape sequences printed verbatim in panes; content spilling across pane or panel boundaries without clipping; residual terminal-buffer artifacts that are never cleared.
- **Excludes**: intact UI elements drawn more than once (Duplicate Content); well-formed text showing a wrong value (Incorrect Displayed Value); rows that drift while the user scrolls (Navigation Failure).
- **Distinguish from**:
  - *Navigation Failure* (S-B2): code Navigation Failure when the defect appears while the user moves through content and concerns position. Code Screen Corruption when the primary defect is visual wreckage.
  - *Duplicate Content* (S-B11): Screen Corruption produces fragments, tears, or garbage. Duplicate Content repeats complete, recognizable UI elements.
- **Example** (single dev case):
  1. `asheshgoplani/agent-deck#579`: a Neovim status line inside the preview pane paints past the pane's right edge into adjacent panels. The complaint is content leaking across a boundary, not movement.

##### Duplicate Content
- **Definition** [v1]: The same UI content appears more than once, such as duplicated rows, stacked input areas, or old and new frames coexisting.
- **Includes**: input prompts, toolbars, status lines, or message frames repainted next to earlier copies; a UI element drawn a second time in the row that belongs to other content.
- **Excludes**: intentional repetition or multi-line wrapping; partial, garbled remnants (Screen Corruption); a single element still showing an old value (Outdated Display).
- **Distinguish from**:
  - *Screen Corruption* (S-B11): Duplicate Content shows complete, recognizable widgets or frames twice. Screen Corruption shows garbled text, tears, or fragments.
  - *Outdated Display* (S-B6): if an old frame persists *alongside* a new one, code Duplicate Content. If one element merely shows old content, code Outdated Display.
  - *Missing Content* (S-B11): if a duplicated element occupies the place of other content, code Duplicate Content. The displaced content's absence is a consequence.
- **Examples**:
  1. `esengine/DeepSeek-Reasonix#249`: resizing the terminal window draws the input box and bottom toolbar again, stacking copies on screen.
  2. `neovim/neovim#28549`: after `:highlight clear` in a headless instance, the window status line is drawn a second time in the row where the command line should be. The visible defect is a repeated UI element.

##### Missing Content
- **Definition** [v1]: Expected content is absent or unintentionally truncated.
- **Includes**: clipped text endings; characters missing from displayed or copied text; empty panels where content was requested.
- **Excludes**: content that is all present but mis-arranged (Layout Error); output lost because the process died (Session Crash); a duplicated element taking another element's place (Duplicate Content).
- **Distinguish from**:
  - *Layout Error* (S-B1): Missing Content drops characters or elements. Layout Error keeps all content but misplaces, mis-spaces, or wraps it incorrectly.
  - *Input Failure* (S-B1, B.2 Q5): if the action runs but its output is incomplete, code Missing Content, not Input Failure.
- **Example** (single dev case):
  1. `darrenburns/posting#308`: copying a visual-mode selection of the response body with `y` omits the character under the cursor. The copy runs, but its content is incomplete.

##### Layout Error
- **Definition** [v1]: Spacing, alignment, wrapping, formatting, or style structure is wrong.
- **Includes**: spurious blank lines between blocks; misaligned table borders or columns; broken indentation or wrapping; nested Markdown or code-fence structure collapsing the surrounding layout.
- **Excludes**: characters or elements cut off or dropped (Missing Content); colour or emphasis errors with intact geometry (Highlighting Error).
- **Distinguish from**:
  - *Missing Content* (S-B1): Layout Error preserves the content and distorts its arrangement.
  - *Highlighting Error* (S-B8): Layout Error changes line breaks, spacing, or positions. Highlighting Error changes only colour or emphasis.
- **Examples**:
  1. `anomalyco/opencode#11513`: the session transcript renders as misformatted blocks because nested triple-backtick fences break the outer block structure. The text is present but structured wrongly.
  2. `google-gemini/gemini-cli#3942`: Markdown output inserts two or three blank lines between blocks instead of one. Content is intact and only the spacing is wrong.

##### Highlighting Error
- **Definition** [v1]: Highlighting or color scope is incorrect or unavailable.
- **Includes**: search-match highlights on the wrong range, or highlights missing; incorrect syntax or token colouring; theme or highlight attributes lost.
- **Excludes**: displacement, extra lines, or wrapping changes (Layout Error); escape sequences shown as raw characters (Screen Corruption).
- **Distinguish from**:
  - *Layout Error* (S-B8): Highlighting Error changes colour, brightness, reverse video, or emphasis without changing row or column layout.
- **Example** (single dev case):
  1. `neovim/neovim#17810`: when buffer lines are modified from a timer while typing a search on the command line, incremental-search highlighting shows the wrong target. Only the highlight is wrong.

##### Redraw Flicker
- **Definition** [v1]: The screen visibly flashes, jitters, bounces, or redraws too often.
- **Includes**: the screen strobing or flashing on each streamed token or periodic tick; visible jumping caused by full-screen clears before redraw.
- **Excludes**: sustained lag or slow response without visible flashing (Performance Degradation).
- **Distinguish from**:
  - *Performance Degradation* (S-B5): Redraw Flicker is a visible repaint artifact. Performance Degradation is perceived latency or resource consumption.
- **Example** (single dev case):
  1. `esengine/DeepSeek-Reasonix#1714`: on Windows Terminal the TUI flickers continuously while the model is reasoning. The complaint is the flashing itself, not slowness.

##### Cursor Misplacement
- **Definition** [v1]: Cursor position or visibility is wrong.
- **Includes**: the text cursor at a stale or arbitrary offset when an input opens; the cursor on the wrong line or column; the cursor hidden when typing is expected, or visible when it should be hidden.
- **Excludes**: scrolling or list selection moving to the wrong place (Navigation Failure); keystrokes that produce no text (Input Failure).
- **Distinguish from**:
  - *Navigation Failure* (S-B9): Cursor Misplacement concerns where the text cursor is drawn. Navigation Failure concerns scrolling, viewport, or selection movement through content.
- **Example** (single dev case):
  1. `asheshgoplani/agent-deck#604`: opening the session-rename input places the cursor at a column carried over from the previous rename instead of at the end of the pre-filled name.

#### Interaction Failures

##### Input Failure
- **Definition** [v1]: A key, paste, shortcut, or text input action does not produce the expected local effect.
- **Includes**: key combinations that do nothing (e.g. Shift+Tab); single-letter shortcuts firing instead of typed text; hotkeys or documented keys with no effect; pastes that are dropped.
- **Excludes**:
  - actions that take effect but lead to a wrong mode, loop, or stalled workflow (Interaction Flow Disruption);
  - particular characters that cannot be entered as text (Text Encoding Failure);
  - actions that run but produce incomplete output (Missing Content);
  - scrolling input that fails to scroll (Navigation Failure).
- **Distinguish from**:
  - *Interaction Flow Disruption* (S-B3): Input Failure is a local action that does not happen, or the wrong action happening. Interaction Flow Disruption is an accepted action after which the interaction goes wrong.
  - *Text Encoding Failure* (S-B7): Input Failure concerns keys and actions, whatever text is involved. Text Encoding Failure concerns particular characters.
- **Examples**:
  1. `asheshgoplani/agent-deck#344`: typing into the new-session form fails because single-letter shortcuts (`s`, `w`, `m`, `y`) toggle options instead of entering text. A different action replaces the intended one.
  2. `esengine/DeepSeek-Reasonix#373`: on Windows PowerShell 7, Shift+Tab does nothing instead of cycling edit modes. A key combination fails, not a character (S-B7).
  3. `asheshgoplani/agent-deck#564`: on the first screen of the setup guide, pressing Esc has no effect although the UI says Esc is available. The key has no effect at all (S-B3).

##### Navigation Failure
- **Definition** [v1]: Scrolling, paging, selection movement, or link navigation behaves incorrectly.
- **Includes**: mouse-wheel scrolling that does not work; the viewport jumping without being asked; linked or scroll-bound views going out of step; rows or selection drifting while scrolling a list.
- **Excludes**: visual wreckage unrelated to movement (Screen Corruption); text that cannot be typed into a focused form (Input Failure); the text cursor's position inside an input field (Cursor Misplacement).
- **Distinguish from**:
  - *Screen Corruption* (S-B2): Navigation Failure applies when the defect concerns position while moving through content.
  - *Cursor Misplacement* (S-B9).
- **Examples**:
  1. `esengine/DeepSeek-Reasonix#1266`: in a Linux terminal, the mouse wheel no longer scrolls the output history; only arrow keys and PgUp/PgDn work.
  2. `neovim/neovim#25697`: with `'inccommand'` enabled, executing `:set number` scrolls a window to the top unexpectedly. The viewport moved without being asked.
  3. `asheshgoplani/agent-deck#607`: scrolling the session list up and down produces rows with increasing vertical offset across all tested terminals. The defect appears while moving through the list (S-B2).

##### Interaction Flow Disruption
- **Definition** [v1]: A multi-step interaction stalls, enters a wrong mode, or lacks required feedback.
- **Includes**: selection dialogs that re-prompt indefinitely; mode or focus changes that land in an unintended mode; workflows that finish without their required outcome (e.g. an item is not saved) or without feedback.
- **Excludes**: an isolated key that does nothing or triggers the wrong action (Input Failure); a stale indicator while the interaction proceeds normally (Outdated Display); a whole application frozen (Performance Degradation).
- **Distinguish from**:
  - *Input Failure* (S-B3): Interaction Flow Disruption is a dead end, loop, wrong mode, or missing outcome after the action was accepted.
  - *Outdated Display* (S-B6): Interaction Flow Disruption blocks or derails the interaction. Outdated Display lets it finish but leaves an indicator un-refreshed.
  - *Performance Degradation* (S-B10).
- **Examples**:
  1. `esengine/DeepSeek-Reasonix#737`: after switching sessions with `/session`, a newly created session is not saved automatically. The workflow completes without its required outcome.
  2. `google-gemini/gemini-cli#7669`: choosing "Modify with external editor" and then an editor returns to the confirmation prompt again and again instead of opening the file. The interaction loops.
  3. `neovim/neovim#7164`: clicking a terminal buffer while in Insert mode in another buffer leaves the terminal buffer in Insert mode instead of Terminal mode. The click takes effect, but the result is the wrong mode.

#### State Display Failures

##### Outdated Display
- **Definition** [v1]: The UI shows a previously valid state that failed to refresh after a state change.
- **Includes**: progress spinners still running after the work has finished; dialogs or fields reopening with content left over from a previous use; status indicators that never clear or advance after a task ends.
- **Excludes**:
  - old and new frames both visible (Duplicate Content);
  - values wrong even where freshly produced (Incorrect Displayed Value);
  - cursor position (Cursor Misplacement);
  - a workflow blocked by the stale state (Interaction Flow Disruption).
- **Distinguish from**:
  - *Incorrect Displayed Value* (S-B4): the complaint is that an existing element did not change after an event.
  - *Duplicate Content* / *Interaction Flow Disruption* / *Input Failure* (S-B6).
- **Examples**:
  1. `asheshgoplani/agent-deck#741`: reopening the new-session dialog shows the query entered for the previous conversation instead of an empty field. A reused element was not reset.
  2. `esengine/DeepSeek-Reasonix#557`: tool-card spinners occasionally keep spinning after the underlying work has finished. The indicator never advanced.

##### Incorrect Displayed Value
- **Definition** [v1]: A displayed number, status, label, or identity is semantically wrong.
- **Includes**: a status line or panel figure that disagrees with another view of the same quantity; a label naming the wrong entity (model, session, file); wrong counters or totals.
- **Excludes**:
  - an existing element left un-refreshed after an event (Outdated Display);
  - corrupted characters (Text Encoding Failure);
  - wrong highlighting (Highlighting Error);
  - wrong cursor position (Cursor Misplacement).
- **Distinguish from**:
  - *Outdated Display* (S-B4): Incorrect Displayed Value is wrong where it is freshly produced, for example in elements created after the event or in two simultaneous displays that disagree.
- **Examples**:
  1. `esengine/DeepSeek-Reasonix#1479`: the cache-hit percentage shown by `/cost` disagrees with the one in the bottom status bar. Two simultaneous displays of one quantity conflict.
  2. `esengine/DeepSeek-Reasonix#403`: after switching the model to PRO, the TUI keeps naming FLASH on cards produced in later iterations. The wrong identity appears on newly produced elements (S-B4).

#### Process Failures

##### Session Crash
- **Definition** [v1]: The program terminates unexpectedly, such as by panic, assertion failure, out-of-memory error, or invalid runtime operation.
- **Includes**: fatal panics; uncaught exceptions that end the runtime; segmentation faults; unhandled-error exits when a command runs.
- **Excludes**: freezes in which the process stays alive (Performance Degradation); deliberate, graceful exits with an explanatory message.
- **Distinguish from**:
  - *Performance Degradation* (S-B10): Session Crash means the process ended. Performance Degradation means it is still running but slow or frozen.
- **Examples**:
  1. `dlvhdr/gh-dash#795`: the application panics with `strings: negative Repeat count`.
  2. `google-gemini/gemini-cli#10258`: on Windows, running a shell command crashes the CLI with `Cannot resize a pty that has already exited`.
  3. `google-gemini/gemini-cli#16418`: entering the Unicode character `؂` makes the CLI terminate with an error. The terminal is unusable afterwards, but the reported failure is the crash (S-B10).

##### Performance Degradation
- **Definition** [v1]: The program becomes noticeably slow or resource-intensive.
- **Includes**: input latency while typing; memory growth that makes the UI sluggish; frame-rate drops in long sessions; a whole application frozen while its process remains alive.
- **Excludes**: visible flashing at normal speed (Redraw Flicker); process termination (Session Crash); a single workflow stalling while the rest of the UI responds (Interaction Flow Disruption).
- **Distinguish from**:
  - *Redraw Flicker* (S-B5): Performance Degradation is delay, lag, or unresponsiveness.
  - *Session Crash* / *Interaction Flow Disruption* (S-B10).
- **Example** (single dev case):
  1. `esengine/DeepSeek-Reasonix#1597`: typing in the TUI feels delayed, even for plain letters, and a commenter reports growing Node.js memory use in PowerShell.

##### Text Encoding Failure
- **Definition** [v1]: Text, character width, escape, or Unicode semantics are corrupted inside the application.
- **Includes**: particular printable characters that cannot be entered while others can; mojibake or replaced characters; multi-byte, wide, or combining characters measured or displayed wrongly.
- **Excludes**: key combinations, shortcuts, or command keys that fail (Input Failure); crashes triggered by a character (Session Crash).
- **Distinguish from**:
  - *Input Failure* (S-B7): Text Encoding Failure is selective by *character identity*. The mechanism (e.g. a terminal keyboard protocol) is root-cause evidence and does not decide the symptom.
- **Example** (single dev case):
  1. `esengine/DeepSeek-Reasonix#683`: under Ghostty on Ubuntu, typing `@` or `_` produces nothing, while other characters, and the same characters in other CLIs, work. The failure is tied to specific characters, not to a key action.

### B.4 Boundary rules

| # | Boundary | Rule | Example (dev only) |
|---|---|---|---|
| S-B1 | Missing Content vs Layout Error (and Input Failure) | Code **Missing Content** when expected text or elements are absent or truncated, including in output produced by a user action that otherwise ran. Code **Layout Error** when all content is present but its spacing, alignment, wrapping, or structure is distorted. Code **Input Failure** only when the action itself does not happen. | `darrenburns/posting#308`: the copy runs but omits the character under the cursor (Missing Content). `google-gemini/gemini-cli#3942`: all text appears, but with extra blank lines between blocks (Layout Error). |
| S-B2 | Screen Corruption vs Navigation Failure | Code **Navigation Failure** when the user's primary task is moving through content and the defect concerns position (viewport, rows, selection) while moving. Code **Screen Corruption** when the primary defect is visual wreckage: garbage, ghost artifacts, unclipped overflow, or raw escapes. | `asheshgoplani/agent-deck#607`: scrolling the session list makes rows drift (Navigation Failure). `asheshgoplani/agent-deck#579`: a status line bleeds across a pane boundary (Screen Corruption). |
| S-B3 | Input Failure vs Interaction Flow Disruption | Code **Input Failure** when a key, shortcut, click, or paste has no effect or triggers a different action. Code **Interaction Flow Disruption** when the action is accepted but the interaction then stalls, loops, enters a wrong mode, or finishes without its required outcome or feedback. | `asheshgoplani/agent-deck#564`: Esc on the first setup screen has no effect at all (Input Failure). `google-gemini/gemini-cli#7669`: the chosen action is accepted but the dialog loops (Interaction Flow Disruption). `neovim/neovim#7164`: the click takes effect but leaves the wrong mode (Interaction Flow Disruption). |
| S-B4 | Outdated Display vs Incorrect Displayed Value | Code **Outdated Display** when an element that existed before an event keeps showing pre-event content after it, because it was not refreshed, cleared, reset, or advanced; this includes a reused dialog or field reopening with leftover content. Code **Incorrect Displayed Value** when the value is wrong even where it is freshly produced: elements created after the event carry it, it never matched the state, or two displays of the same quantity disagree. The reporter's wording ("still shows", "stuck", "not cleared" vs "wrong", "incorrect", "inconsistent") is supporting evidence. | `asheshgoplani/agent-deck#741`: a reopened dialog shows the previous query (Outdated Display). `esengine/DeepSeek-Reasonix#403`: cards produced after the model switch still name the old model (Incorrect Displayed Value). `esengine/DeepSeek-Reasonix#1479`: two displays disagree (Incorrect Displayed Value). |
| S-B5 | Redraw Flicker vs Performance Degradation | Code **Redraw Flicker** when the screen visibly flashes, jitters, or strobes while updating. Code **Performance Degradation** when the complaint is input lag, slow response, or resource consumption. Excessive repainting can cause both; code the one the reporter complains about. | `esengine/DeepSeek-Reasonix#1714`: the screen flickers during streaming (Redraw Flicker). `esengine/DeepSeek-Reasonix#1597`: typing is delayed (Performance Degradation). |
| S-B6 | Outdated Display vs Duplicate Content / Interaction Flow Disruption / Input Failure | Code **Outdated Display** when one element passively shows stale content while the interaction continues normally. Code **Duplicate Content** when old and new frames or elements are visible at the same time. Code **Interaction Flow Disruption** when the stale state stops the user from proceeding. Code **Input Failure** when the user's action itself did not happen; a stale display is then only its consequence. | `esengine/DeepSeek-Reasonix#557`: spinners keep running after the work finished (Outdated Display). `esengine/DeepSeek-Reasonix#249`: old and new toolbars are stacked on screen (Duplicate Content). |
| S-B7 | Input Failure vs Text Encoding Failure | Code **Text Encoding Failure** when the failure is selective by character identity: particular characters are dropped, garbled, replaced, or mis-measured, or cannot be entered as text, while others work. Code **Input Failure** when a key, key combination, shortcut, or paste fails to produce its action, whatever text is involved. Decide from the observation; a keyboard-protocol mechanism in the patch does not make an Input Failure into a Text Encoding Failure, or the reverse. | `esengine/DeepSeek-Reasonix#683`: the characters `@` and `_` cannot be typed (Text Encoding Failure). `esengine/DeepSeek-Reasonix#373`: the Shift+Tab combination does nothing (Input Failure), even though both fixes concern terminal key encodings. |
| S-B8 | Layout Error vs Highlighting Error | Code **Highlighting Error** when only colour, brightness, reverse video, or highlight scope is wrong. Code **Layout Error** when spacing, positioning, table structure, line wraps, or margins are wrong. | `neovim/neovim#17810`: incremental search highlights the wrong target (Highlighting Error). `anomalyco/opencode#11513`: nested code fences break the transcript structure (Layout Error). |
| S-B9 | Cursor Misplacement vs Navigation Failure | Code **Cursor Misplacement** when the text cursor's drawn position or visibility is wrong, including where it lands when a view or input opens. Code **Navigation Failure** when scrolling, the viewport, or selection movement through content goes to the wrong place or moves unasked. | `asheshgoplani/agent-deck#604`: the rename input opens with the cursor at a stale column (Cursor Misplacement). `asheshgoplani/agent-deck#607`: moving through the session list makes rows drift (Navigation Failure). |
| S-B10 | Session Crash vs Performance Degradation vs Interaction Flow Disruption | Code **Session Crash** when the process terminates or the reporter reports a crash or fatal error, even if the terminal is left unusable afterwards. Code **Performance Degradation** when the whole application is slow or frozen while its process is alive. Code **Interaction Flow Disruption** when one workflow stalls or loops while the rest of the UI still responds. | `google-gemini/gemini-cli#16418`: the CLI terminates with an error and leaves the terminal hung (Session Crash). `google-gemini/gemini-cli#7669`: one dialog loops while the application keeps running (Interaction Flow Disruption). |
| S-B11 | Duplicate Content vs Screen Corruption / Missing Content | Code **Duplicate Content** when a complete, recognizable UI element is drawn more than once, including when the copy occupies the place of other content. Code **Screen Corruption** when what appears is fragments, garbage, or spill-over rather than a repeated element. Code **Missing Content** only when content is absent with nothing repeated in its place. | `neovim/neovim#28549`: the status line appears a second time where the command line belongs (Duplicate Content). `asheshgoplani/agent-deck#579`: a status line paints beyond its pane (Screen Corruption). |

---

## Part C. Root-cause taxonomy

### C.1 Structure

| Domain | Leaves |
|---|---|
| Rendering & Layout Faults | Screen Synchronization Fault; Layout Projection Fault; Presentation Contract Fault |
| Interaction & State Faults | State Management Fault; Event Action Fault |
| Terminal & Session Faults | Terminal Adaptation Fault; Session Runtime Fault |
| Protocol & Encoding Faults | Escape Sequence Handling Fault; Keyboard Sequence Parsing Fault; Unicode Text Handling Fault |

### C.2 Locating the first semantic failure

Apply the first-semantic-failure principle (A.2) and the evidence rules (A.3) along this causal chain, from trigger to symptom:

1. terminal or user input, and the environment;
2. protocol decoding and terminal adaptation;
3. action dispatch and application state;
4. layout and rendering;
5. terminal output and the user-visible symptom.

Assign the root-cause leaf to the earliest failed invariant in that chain that explains the reported symptom. Never assign it to the final visual manifestation merely because that is where the symptom appears. For example, if the renderer correctly displays a stale value, the root cause is in state management, not presentation.

Do not infer the root cause from the symptom leaf. Trace it through the fix patch and PR rationale.

**Repaint test.**

> If the application had its current logical state and simply repainted the affected surface from scratch, would the symptom disappear?

- If yes, prefer Screen Synchronization Fault.
- If no, the failure is earlier (state, action, terminal, session, protocol, encoding) or in geometry (Layout Projection Fault).
- Geometry that the application computes (widths, heights, row counts, scroll amounts, coordinates) is *not* logical state for this test. A fresh repaint recomputes it, so a wrong geometry calculation fails the test.

### C.3 Ordered decision procedure

Steps 1–2 are preparation. From step 3 onwards, stop at the first applicable question. Each question asks where the *first* failure lies.

1. **Establish the contract.** State the expected behaviour as an observable condition. Identify the triggering input, the terminal environment, the relevant state transition, and the reported symptom.
2. **Trace the causal chain.** Use the fix patch and PR description to follow the data or control flow from trigger to symptom (C.2).
3. **Unicode semantics.** Is the first failure in handling codepoints, graphemes, byte offsets, character widths, or Unicode literals?
   → **Protocol & Encoding Faults › Unicode Text Handling Fault**
4. **Keyboard protocol decoding.** Is the first failure in interpreting a terminal-generated sequence that represents a key, modifier, or keyboard-protocol event?
   → **Protocol & Encoding Faults › Keyboard Sequence Parsing Fault**
5. **Other terminal control sequences.** Is the first failure in emitting, parsing, filtering, framing, or suppressing an OSC, CSI, DCS, SGR, or other terminal control sequence? Answer `no` if the failure is in choosing which terminal capability to use.
   → **Protocol & Encoding Faults › Escape Sequence Handling Fault**
6. **Terminal adaptation.** Is the first failure in detecting terminal capabilities or the host, choosing a protocol, mode, or fallback, negotiating modes, or handling terminal-specific compatibility?
   → **Terminal & Session Faults › Terminal Adaptation Fault**
7. **Session runtime.** Is the first failure in the PTY lifecycle, child-process state, resize timing against a live or exited PTY, attach/detach state, or the terminal environment of a running child process?
   → **Terminal & Session Faults › Session Runtime Fault**
8. **Event/action semantics.** Is the decoded input and application state otherwise valid, but the input is routed to the wrong target, keybinding, focus, mode, command, or action, or the handler's control flow selects no outcome (R-B11)?
   → **Interaction & State Faults › Event Action Fault**
9. **Application state.** Is stored, derived, view-local, contextual, transient, or lifecycle state already wrong before rendering or before the action completes? Geometry computed by layout or scrolling code is not "state" here (C.2, R-B5).
   → **Interaction & State Faults › State Management Fault**
10. **Rendering synchronization.** Is the logical state correct, but the screen surface, cursor, viewport, dirty region, or repaint timing is not synchronized with it? In other words, does it pass the repaint test?
    → **Rendering & Layout Faults › Screen Synchronization Fault**
11. **Layout projection.** Is the logical content correct, but its terminal geometry or structure is computed wrongly? This covers width, height, wrapping, clipping, spacing, scroll amounts, coordinate systems, and pane, list, or table calculations.
    → **Rendering & Layout Faults › Layout Projection Fault**
12. **Presentation contracts.** Is the remaining failure a violation of a component or renderer contract: markup, theme or style tokens, highlighting support, containment, or the input type a presentation component expects?
    → **Rendering & Layout Faults › Presentation Contract Fault**
13. **No exact fit.** Choose the closest leaf and record `NO_FIT:` with a short explanation in `notes`. Do not create an additional category.

### C.4 Leaf definitions

#### Rendering & Layout Faults

##### Screen Synchronization Fault
- **Definition** [v1]: The screen surface is not synchronized with logical state, such as repaint timing, cursor synchronization, viewport synchronization, or dirty-region handling.
- **Includes**:
  - missed, delayed, partial, excessive, or wrongly scoped invalidation or re-rendering;
  - stale terminal surfaces left by incremental redraw;
  - an on-screen viewport or cursor not updated to match state that is itself correctly computed;
  - redraws at the wrong lifecycle point, or redraws that omit a required clear, repaint, or re-application.
- **Excludes**:
  - application state that is wrong before rendering;
  - width, height, wrapping, clipping, scroll-amount, or coordinate calculations (these fail the repaint test);
  - choosing a terminal capability or a host-specific behaviour;
  - renderer markup, theme, or component-contract violations.
- **Distinguish from**:
  - *State Management Fault* (R-B1): would a fresh repaint from the current state fix the issue?
  - *Layout Projection Fault* (R-B5): is the problem whether the frame was refreshed, or the geometry of a fresh frame?
  - *Terminal Adaptation Fault* (R-B7, R-B14).
- **Typical fix shape**:
  - add or move an invalidation, clear, repaint, viewport update, cursor synchronization, or dirty-region update;
  - throttle, coalesce, or memoize redraws at the correct boundary.
- **Examples**:
  1. `asheshgoplani/agent-deck#607`: navigation caused row-offset drift because the full repaint cleared only on a timer. The fix also clears on key and wheel events.
  2. `neovim/neovim#17810`: a redraw cleared incremental-search highlighting without re-applying it. The fix re-applies the highlight after the screen is updated.
  3. `esengine/DeepSeek-Reasonix#1597`: each keypress re-rendered the parent and re-entered static history rendering, delaying input. The fix isolates static history from unrelated re-renders (R-B14).

##### Layout Projection Fault
- **Definition** [v1]: Data is projected incorrectly into terminal layout, including width, height, wrapping, clipping, or structural list/table/pane projection.
- **Includes**:
  - negative or otherwise invalid geometry;
  - wrong screen-line counts, pane dimensions, wrapping, clipping, padding, or alignment;
  - scroll or viewport amounts computed in the wrong coordinate system (e.g. buffer lines vs screen lines);
  - structural layout calculations that panic or place content at the wrong coordinates.
- **Excludes**:
  - a correct frame that was not repainted;
  - wrong underlying values or lifecycle state;
  - terminal control-byte semantics;
  - Unicode width or grapheme measurement when that measurement is the first failure;
  - a renderer violating a markup, style, or component-input contract.
- **Distinguish from**:
  - *Screen Synchronization Fault* (R-B5): would a full repaint still produce the wrong geometry?
  - *Presentation Contract Fault* (R-B6): the geometry is valid, but structured content or markup is interpreted wrongly.
  - *Unicode Text Handling Fault* (R-B9).
- **Typical fix shape**: correct width, height, or row-count arithmetic; clamp invalid dimensions; use the correct virtual-versus-physical coordinate system; update wrapping or clipping calculations.
- **Examples**:
  1. `dlvhdr/gh-dash#795`: a narrow sidebar produced a negative progress-bar width that reached `strings.Repeat`. The fix clamps the width to zero.
  2. `google-gemini/gemini-cli#3942`: Markdown blocks were laid out with excessive vertical spacing. The fix normalizes block spacing and code-block dimensions.
  3. `neovim/neovim#29751`: scroll-bound windows were scrolled by a count in buffer lines while the current window scrolled by screen lines including virtual lines. The fix computes top lines in screen-line coordinates. A fresh repaint would not have fixed it (R-B5).

##### Presentation Contract Fault
- **Definition** [v1]: A component or renderer violates a presentation contract, such as theme tokens, markup containment, highlighting support, or renderer input type expectations.
- **Includes**:
  - invalid nesting or containment of markup passed to a renderer;
  - a component receiving content in a representation it does not support;
  - incorrect style, theme, highlight, or presentation-token contracts;
  - presentation-specific formatting rules that are semantically wrong even when the geometry is valid.
- **Excludes**:
  - terminal control-byte framing or filtering;
  - wrong terminal capability or fallback selection;
  - general width, height, wrapping, or clipping arithmetic;
  - a stale or missing repaint of an otherwise correct presentation.
- **Distinguish from**:
  - *Escape Sequence Handling Fault* (R-B4): is the failing artifact a terminal control sequence, or already-structured content?
  - *Layout Projection Fault* (R-B6): the renderer receives valid geometry but formats content under the wrong markup or style contract.
- **Typical fix shape**: change the renderer's input contract, remove invalid outer markup, normalize structured content, or apply the correct theme or highlight representation.
- **Example** (single dev case):
  1. `anomalyco/opencode#11513`: wrapping each tool invocation in an outer triple-backtick block nested Markdown fences invalidly and broke transcript rendering. The fix removes the outer wrapper.

#### Interaction & State Faults

##### State Management Fault
- **Definition** [v1]: Application state, derived state, local view state, context propagation, or transient lifecycle state is not maintained correctly.
- **Includes**:
  - stale, leaked, missing, or wrongly derived state;
  - incorrect state snapshots or context propagation;
  - failure to reset state between dialogs, sessions, turns, or modes;
  - a correctly selected handler that writes the wrong value, or omits a required follow-up state update, persistence, or cleanup (R-B11).
- **Excludes**:
  - a key or event routed to the wrong handler, or a handler that selects no outcome;
  - geometry computed by layout or scroll code (widths, heights, row counts, scroll amounts, coordinates), even when stored in a view object (Layout Projection Fault);
  - correct state rendered without a repaint;
  - PTY or child-process lifecycle errors;
  - failures whose first point is protocol decoding or terminal adaptation.
- **Distinguish from**:
  - *Event Action Fault* (R-B2, R-B11): was the intended handler or action selected and run? If it ran but stored, derived, reset, or propagated the wrong state, use State Management Fault.
  - *Screen Synchronization Fault* (R-B1).
  - *Session Runtime Fault* (R-B10).
- **Typical fix shape**: correct a reducer or state transition; derive a value from the authoritative source; reset or initialize view state; propagate context; persist state at the correct lifecycle boundary.
- **Examples**:
  1. `esengine/DeepSeek-Reasonix#1479`: `/cost` used the last turn's cache ratio while the status bar used the session aggregate. The fix makes both read the same derived summary.
  2. `asheshgoplani/agent-deck#741`: the dialog kept the previous session's start query. The fix resets that input when the dialog opens.
  3. `esengine/DeepSeek-Reasonix#403`: model badges kept a stale model snapshot after a dashboard preset change and after `/pro` escalation. The fix propagates the effective model into card state.

##### Event Action Fault
- **Definition** [v1]: Input routing, keybinding, action registration, focus handling, mode handling, or action availability is wrong.
- **Includes**:
  - a key, mouse event, command, or shortcut dispatched to the wrong target;
  - wrong focus or mode selection;
  - actions that are unavailable, shadowed, or intercepted prematurely;
  - a handler whose control flow selects the wrong next action or no action, so the interaction cannot reach an outcome.
- **Excludes**:
  - failure to decode the terminal sequence into the intended key;
  - wrong state written after the correct action runs;
  - multi-process or PTY lifecycle races;
  - layout or presentation errors after a correct action.
- **Distinguish from**:
  - *Keyboard Sequence Parsing Fault* (R-B8): did the application receive the intended key semantics?
  - *State Management Fault* (R-B2, R-B11): routing is correct, but the handler fails to update, reset, or propagate state.
- **Typical fix shape**: change keybinding precedence, focus checks, mode guards, action registration, command dispatch, or the handling of an unavailable action.
- **Examples**:
  1. `asheshgoplani/agent-deck#344`: single-letter shortcuts intercepted letters typed into focused form fields. The fix suppresses the shortcuts while a text input has focus.
  2. `neovim/neovim#7164`: entering a terminal buffer while in Insert mode left it in the wrong mode. The fix redirects to Terminal mode.
  3. `google-gemini/gemini-cli#7669`: when no editor was available, the "modify with external editor" path returned without choosing an outcome, so the confirmation loop repeated. The fix resolves an available editor or prompts for one (R-B11).

#### Terminal & Session Faults

##### Terminal Adaptation Fault
- **Definition** [v1]: Terminal capability detection, negotiation, renderer fallback, or compatibility handling is wrong.
- **Includes**:
  - choosing an unsuitable terminal protocol or mode;
  - wrong detection of the terminal family, multiplexer, host, or capability;
  - a missing or inappropriate compatibility fallback;
  - terminal-specific behaviour caused by using a capability that the environment does not support, or that should not be enabled there.
- **Excludes**:
  - malformed or wrongly filtered escape bytes after the correct protocol was chosen;
  - PTY or child-process lifecycle errors;
  - ordinary application state or action routing;
  - generic redraw timing not caused by terminal adaptation.
- **Distinguish from**:
  - *Escape Sequence Handling Fault* (R-B3, R-B13): is the defect the choice or detection of a capability, or the bytes that implement the choice?
  - *Screen Synchronization Fault* (R-B7, R-B14): the terminal is identified correctly and the application simply fails to repaint.
  - *Session Runtime Fault* (R-B15).
- **Typical fix shape**: improve environment detection, select a compatible mode, add a terminal-specific fallback, expose a configuration override, or emit an actionable warning.
- **Examples**:
  1. `esengine/DeepSeek-Reasonix#1266`: full SGR mouse capture was the default where alternate-scroll mode was appropriate. The fix changes the default mode and adds overrides.
  2. `esengine/DeepSeek-Reasonix#1714`: Windows Terminal and WSL were not recognized as hosts that need a slower paint cadence. The fix extends host detection.
  3. `google-gemini/gemini-cli#14426`: compatibility heuristics and warnings were missing for tmux, GNU screen, JetBrains, and low-feature terminals. The fix adds environment-specific detection and guidance.

##### Session Runtime Fault
- **Definition** [v1]: Runtime session state such as PTY lifecycle, resize handling, or child-process terminal environment is incorrect.
- **Includes**:
  - operations performed after a PTY or child process has exited;
  - attach, detach, resize, or teardown races;
  - a wrong child-process terminal environment or wrong lifecycle bookkeeping;
  - failures specific to whether a session exists or is ready.
- **Excludes**:
  - terminal capability selection or protocol negotiation;
  - application-level session names, cards, or persistence;
  - malformed input or escape-sequence parsing;
  - an ordinary rendering failure after a valid runtime event.
- **Distinguish from**:
  - *State Management Fault* (R-B10): is the failed object the application's logical state, or the actual PTY or child-process lifecycle?
  - *Terminal Adaptation Fault* (R-B15): the runtime is valid but the chosen terminal capability is wrong.
- **Typical fix shape**: guard operations by lifecycle state, handle exit and resize races, make teardown idempotent, or ignore a narrowly defined harmless operation on an exited session.
- **Example** (single dev case):
  1. `google-gemini/gemini-cli#10258`: a resize was attempted after a Windows PTY had exited. The fix ignores that specific exited-PTY error instead of crashing.

#### Protocol & Encoding Faults

##### Escape Sequence Handling Fault
- **Definition** [v1]: OSC, CSI, SGR, DCS, or other terminal escape sequences are emitted, isolated, parsed, or suppressed incorrectly.
- **Includes**:
  - wrong escape-sequence framing, termination, or filtering;
  - control sequences or terminal replies leaking into application input;
  - control sequences that paint, erase, move, or change terminal state outside their intended surface;
  - wrong handling of terminal replies when the issue is the concrete sequence boundary, not capability selection.
- **Excludes**:
  - choosing the wrong terminal mode or fallback;
  - keyboard sequences whose key semantics are the first failure;
  - ordinary structured markup or theme formatting;
  - PTY lifecycle failures.
- **Distinguish from**:
  - *Terminal Adaptation Fault* (R-B3, R-B13): the chosen capability was appropriate, but its bytes were mishandled.
  - *Keyboard Sequence Parsing Fault* (R-B12): the sequence represents a user key and the defect is failure to recover the key semantics.
  - *Presentation Contract Fault* (R-B4).
- **Typical fix shape**: correct sequence emission, parser state, framing, whitelist, suppression, sanitization, or clear/erase behaviour.
- **Examples**:
  1. `asheshgoplani/agent-deck#731`: an iTerm2 XTVERSION DCS reply was passed into the wrapped agent as text. The fix filters terminal replies at the PTY input boundary.
  2. `asheshgoplani/agent-deck#579`: captured CSI K/J erase sequences painted past the preview pane's clipping boundary. The fix strips those sequences before rendering the pane.

##### Keyboard Sequence Parsing Fault
- **Definition** [v1]: Terminal keyboard protocol sequences are not interpreted as the intended key semantics.
- **Includes**:
  - missing or wrong decoding of CSI, SS3, modifyOtherKeys, Kitty, back-tab, or platform-specific keyboard sequences;
  - errors in reconstructing modifiers, keycodes, or printable characters;
  - dropping a valid keyboard sequence because the parser does not map it.
- **Excludes**:
  - an application that receives the intended key but routes it to the wrong action;
  - non-keyboard terminal replies and display-control sequences;
  - Unicode width or grapheme errors after a character has been decoded;
  - the terminal capability choice that caused the sequence to be emitted.
- **Distinguish from**:
  - *Event Action Fault* (R-B8): does the decoded event already carry the intended key and modifier semantics?
  - *Escape Sequence Handling Fault* (R-B12): the sequence is not a user-key event.
- **Typical fix shape**: extend sequence tables, add generic protocol decoding, normalize modifier encodings, preserve partial sequences across reads, or add a fallback parser path.
- **Examples**:
  1. `esengine/DeepSeek-Reasonix#373`: the PowerShell, modifyOtherKeys, and Kitty encodings of Shift+Tab were not recognized. The fix maps all of them to Shift+Tab.
  2. `esengine/DeepSeek-Reasonix#683`: generic modifyOtherKeys and Kitty envelopes for characters such as `@` and `_` were dropped. The fix reconstructs printable and modified keys from their codepoints.

##### Unicode Text Handling Fault
- **Definition** [v1]: Unicode width, grapheme, codepoint, byte offset, or escape literal semantics are handled incorrectly.
- **Includes**:
  - wrong character-cell width or grapheme-boundary calculations;
  - byte/codepoint indexing errors;
  - Unicode sequences that crash, truncate, split, or misplace text;
  - confusion between literal escape content and decoded text, when Unicode semantics are the first failure.
- **Excludes**:
  - a terminal keyboard envelope that was not parsed;
  - ordinary layout arithmetic using widths that are already correct;
  - terminal capability negotiation;
  - application state or action routing.
- **Distinguish from**:
  - *Layout Projection Fault* (R-B9): did the layout algorithm receive a wrong Unicode measurement or boundary? If the measurement itself is wrong, use Unicode Text Handling Fault.
- **Typical fix shape**: use grapheme-aware iteration, correct codepoint/byte conversion, repair width tables, validate Unicode sequences, or preserve Unicode-aware offsets through rendering.
- **Example** (single dev case):
  1. `google-gemini/gemini-cli#16418`: a Unicode sequence that the string-width library could not handle crashed the CLI. The fix addresses Unicode sequence handling, not layout geometry.

### C.5 Boundary rules

| # | Boundary | Rule | Example (dev only) |
|---|---|---|---|
| R-B1 | Screen Synchronization vs State Management | Use **Screen Synchronization Fault** when the logical state is correct and repainting from it would repair the screen. Use **State Management Fault** when the value, lifecycle state, or derived state is already wrong before rendering. | `esengine/DeepSeek-Reasonix#1479`: `/cost` selected the wrong aggregate (State Management Fault). `neovim/neovim#17810`: a redraw removed a correct highlight without restoring it (Screen Synchronization Fault). |
| R-B2 | Event Action vs State Management | Use **Event Action Fault** when the wrong handler, focus target, mode, or action is selected. Use **State Management Fault** when the intended handler runs but stores, derives, resets, or propagates the wrong state. | `asheshgoplani/agent-deck#344`: shortcuts pre-empt focused text input (Event Action Fault). `asheshgoplani/agent-deck#741`: the dialog opens with retained input state (State Management Fault). |
| R-B3 | Terminal Adaptation vs Escape Sequence Handling | Use **Terminal Adaptation Fault** for choosing or detecting the wrong capability, protocol, or fallback. Use **Escape Sequence Handling Fault** when the chosen protocol is appropriate but the concrete control bytes are emitted, framed, parsed, filtered, or suppressed incorrectly. | `esengine/DeepSeek-Reasonix#1266`: full mouse capture was the wrong default (Terminal Adaptation Fault). `asheshgoplani/agent-deck#579`: CSI K/J bytes escaped the pane (Escape Sequence Handling Fault). |
| R-B4 | Presentation Contract vs Escape Sequence Handling | Use **Escape Sequence Handling Fault** when the failure involves terminal control bytes such as CSI, OSC, DCS, SGR, or erase/movement commands. Use **Presentation Contract Fault** when the input is structured content and the renderer applies the wrong markup, style, or containment contract. | `asheshgoplani/agent-deck#731`: a DCS reply leaked into the wrapped session's input (Escape Sequence Handling Fault). `anomalyco/opencode#11513`: nested Markdown fences violated content containment (Presentation Contract Fault). |
| R-B5 | Screen Synchronization vs Layout Projection | Use **Screen Synchronization Fault** when a correctly computed frame is not cleared, invalidated, or refreshed at the right time. Use **Layout Projection Fault** when a fresh repaint would still compute the wrong rows, dimensions, positions, scroll amounts, wrapping, or clipping. A viewport or scroll position computed with the wrong units or coordinate system is Layout Projection Fault, even when the visible effect is that two views are out of step. | `asheshgoplani/agent-deck#607`: the needed clear was missing on navigation (Screen Synchronization Fault). `dlvhdr/gh-dash#795`: the width is negative even in a fresh render (Layout Projection Fault). `neovim/neovim#29751`: scroll amounts were in buffer lines, not screen lines (Layout Projection Fault). |
| R-B6 | Layout Projection vs Presentation Contract | Use **Layout Projection Fault** for geometry and coordinate calculations. Use **Presentation Contract Fault** for semantic formatting, markup, theme, highlighting, or renderer-input rules where geometry is not the primary failure. | `google-gemini/gemini-cli#3942`: the fix removes excessive block padding and normalizes vertical spacing (Layout Projection Fault). `anomalyco/opencode#11513`: the nested fence structure itself is invalid (Presentation Contract Fault). |
| R-B7 | Terminal Adaptation vs Screen Synchronization | Use **Terminal Adaptation Fault** when behaviour differs because the application misidentifies the host or selects an unsuitable terminal behaviour. Use **Screen Synchronization Fault** when host detection is correct but repaint scheduling or invalidation is wrong. | `esengine/DeepSeek-Reasonix#1714`: Windows Terminal/WSL were left out of reduced-paint detection (Terminal Adaptation Fault). `asheshgoplani/agent-deck#607`: the clear was not attached to navigation events (Screen Synchronization Fault). |
| R-B8 | Event Action vs Keyboard Sequence Parsing | Use **Keyboard Sequence Parsing Fault** when the application never obtains the intended key semantics. Use **Event Action Fault** when the intended key is decoded but routed to the wrong action or mode. | `esengine/DeepSeek-Reasonix#373`: Shift+Tab variants were dropped (Keyboard Sequence Parsing Fault). `asheshgoplani/agent-deck#344`: ordinary letters were decoded but intercepted by shortcuts (Event Action Fault). |
| R-B9 | Layout Projection vs Unicode Text Handling | Use **Unicode Text Handling Fault** when the width, grapheme, codepoint, or byte boundary supplied to layout is wrong. Use **Layout Projection Fault** when the Unicode measurements are correct but the layout algorithm uses the wrong geometry or coordinate system. | `google-gemini/gemini-cli#16418`: the Unicode sequence itself caused the crash (Unicode Text Handling Fault). `neovim/neovim#29751`: virtual lines were left out of the scroll-line calculation (Layout Projection Fault). |
| R-B10 | Session Runtime vs State Management | Use **Session Runtime Fault** when the failed object is a PTY, a child process, an attach/detach session, or another runtime terminal resource. Use **State Management Fault** when the failed object is application-level session state, persistence, or derived UI state. | `google-gemini/gemini-cli#10258`: a resize raced with PTY exit (Session Runtime Fault). `esengine/DeepSeek-Reasonix#737`: the new session was given no session name, so nothing was persisted (State Management Fault). |
| R-B11 | Event Action vs State Management for follow-up effects | A correctly selected handler that runs but writes, derives, resets, propagates, or persists the wrong state value, or omits a required follow-up state update, is **State Management Fault**. A handler whose control flow selects the wrong next action or none at all is **Event Action Fault**; this includes failing to handle an action that turns out to be unavailable, so the interaction never reaches an outcome. | `esengine/DeepSeek-Reasonix#737`: the new-session flow ran but passed an empty session identity, which prevented persistence (State Management Fault). `google-gemini/gemini-cli#7669`: the unavailable-editor path returned without choosing any outcome, so the confirmation loop repeated (Event Action Fault). |
| R-B12 | Escape Sequence Handling vs Keyboard Sequence Parsing | Classify by the semantic role of the sequence, not by the fact that both use CSI syntax. A sequence that represents a user key belongs to **Keyboard Sequence Parsing Fault**. A terminal reply or display-control sequence belongs to **Escape Sequence Handling Fault**. | `esengine/DeepSeek-Reasonix#683`: CSI modifyOtherKeys envelopes for typed characters (Keyboard Sequence Parsing Fault). `asheshgoplani/agent-deck#731`: an iTerm2 DCS reply (Escape Sequence Handling Fault). |
| R-B13 | Terminal Adaptation vs Escape Sequence Handling for mode changes | If the application enabled the wrong terminal mode or selected an unsuitable protocol, use **Terminal Adaptation Fault**. If the intended mode is correct but the enable/disable sequences, active-mode bookkeeping, or filtering are wrong, use **Escape Sequence Handling Fault**. | `esengine/DeepSeek-Reasonix#1266`: alternate-scroll should have been chosen instead of full SGR capture (Terminal Adaptation Fault). `asheshgoplani/agent-deck#579`: the sanitizer failed to remove display-erasing sequences (Escape Sequence Handling Fault). |
| R-B14 | Screen Synchronization vs Terminal Adaptation for repaint frequency | A host-specific cadence or fallback chosen from environment information is **Terminal Adaptation Fault**. A generic or correctly chosen cadence that still invalidates or re-renders the wrong things, or at the wrong time, is **Screen Synchronization Fault**. | `esengine/DeepSeek-Reasonix#1714`: host detection decides the flush interval (Terminal Adaptation Fault). `esengine/DeepSeek-Reasonix#1597`: parent re-renders repeatedly re-entered static history rendering and delayed input (Screen Synchronization Fault). |
| R-B15 | Session Runtime vs Terminal Adaptation for resize | If a resize is attempted against an exited, detached, or otherwise invalid PTY, use **Session Runtime Fault**. If the PTY is valid but the terminal host or capability makes the resize or compatibility path unsuitable, use **Terminal Adaptation Fault**. | `google-gemini/gemini-cli#10258`: the PTY had already exited (Session Runtime Fault). `google-gemini/gemini-cli#14426`: the fix detects terminal environments and recommends compatible behaviour (Terminal Adaptation Fault). |
| R-B16 | Primary vs secondary root cause | Assign one primary leaf to the earliest semantic failure. Add a secondary leaf only under the conditions in A.3; never add one merely because the patch touches several layers or also fixes a related issue. | `asheshgoplani/agent-deck#731`: stays Escape Sequence Handling Fault with no secondary leaf, although the same PR also changes which keyboard-related replies pass through the filter. The failure reported in this issue is the leaked DCS reply. |

---

## Appendix A. Issues that may be cited in this codebook

Dev subset (packet numbers are the `order` column of `raw_labels/assignment.csv`). Only these issues appear in this codebook's examples and boundary rules. Held-out issues are never cited. Being cited here does not change how a packet is coded: code every packet, including these, independently from its own evidence.

| Packet | Issue |
|---:|---|
| 002 | google-gemini/gemini-cli#16418 |
| 007 | esengine/DeepSeek-Reasonix#1266 |
| 011 | esengine/DeepSeek-Reasonix#373 |
| 013 | neovim/neovim#25697 |
| 019 | neovim/neovim#7164 |
| 022 | asheshgoplani/agent-deck#731 |
| 023 | dlvhdr/gh-dash#795 |
| 027 | esengine/DeepSeek-Reasonix#1479 |
| 028 | esengine/DeepSeek-Reasonix#1714 |
| 029 | neovim/neovim#28549 |
| 030 | asheshgoplani/agent-deck#607 |
| 035 | asheshgoplani/agent-deck#741 |
| 036 | esengine/DeepSeek-Reasonix#557 |
| 041 | asheshgoplani/agent-deck#564 |
| 049 | esengine/DeepSeek-Reasonix#249 |
| 051 | google-gemini/gemini-cli#10258 |
| 052 | anomalyco/opencode#11513 |
| 057 | esengine/DeepSeek-Reasonix#737 |
| 063 | esengine/DeepSeek-Reasonix#1597 |
| 066 | google-gemini/gemini-cli#3942 |
| 067 | asheshgoplani/agent-deck#344 |
| 069 | neovim/neovim#17810 |
| 072 | asheshgoplani/agent-deck#604 |
| 081 | esengine/DeepSeek-Reasonix#683 |
| 083 | google-gemini/gemini-cli#7669 |
| 087 | esengine/DeepSeek-Reasonix#403 |
| 088 | neovim/neovim#29751 |
| 102 | asheshgoplani/agent-deck#579 |
| 104 | google-gemini/gemini-cli#14426 |
| 105 | darrenburns/posting#308 |
