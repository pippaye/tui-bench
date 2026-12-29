#!/usr/bin/env bash
set -eEuo pipefail
shopt -s failglob

cd /testbed/codex-rs
cargo test -p codex-tui
cargo test -p codex-core --lib --tests -- \
  --skip managed_network_proxy_decider_survives_full_access_start \
  --skip apply_patch_cli_preserves_existing_hard_link_outside_workspace \
  --skip apply_patch_cli_rejects_move_path_traversal_outside_workspace \
  --skip approval_matrix_covers_group \
  --skip approving_apply_patch_for_session_skips_future_prompts_for_same_file \
  --skip approving_execpolicy_amendment_persists_policy_and_skips_future_prompts \
  --skip denying_network_policy_amendment_persists_policy_and_skips_future_network_prompt \
  --skip network_approval_flow_survives_danger_full_access_session_start \
  --skip spawned_subagent_execpolicy_amendment_propagates_to_parent_session \
  --skip code_mode_exec_explicit_max_above \
  --skip code_mode_exec_without_max \
  --skip code_mode_only_guides_all_tools_search_and_calls_deferred_app_tools \
  --skip permission_request_hook_allows_network_approval_without_prompt \
  --skip partial_request_permissions_grants_do_not_preapprove_new_permissions \
  --skip relative_additional_permissions_resolve_against_tool_workdir \
  --skip request_permissions_grants_apply_to_later_exec_command_calls \
  --skip request_permissions_grants_apply_to_later_shell_command_calls \
  --skip request_permissions_preapprove_explicit_exec_permissions_outside_on_request \
  --skip with_additional_permissions_requires_approval_under_on_request \
  --skip workspace_write_with_additional_permissions_can_write_outside_cwd \
  --skip sandbox_denied_shell_command_returns_original_output \
  --skip shell_command_enforces_glob_deny_read_policy \
  --skip unified_exec_enforces_glob_deny_read_policy \
  --skip unified_exec_network_denial_emits_failed_background_end_event \
  --skip unified_exec_runs_under_sandbox \
  --skip unified_exec_short_lived_network_denial_emits_failed_end_event
