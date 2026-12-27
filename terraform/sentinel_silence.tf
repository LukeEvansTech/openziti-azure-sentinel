locals {
  # The demo's event-gen sidecar logs in every minute (openziti_aci.tf), so every
  # window there has authentication events. No other cadence is known here, so
  # without the demo controller the whole-table query stays the default.
  expect_authentication_events = coalesce(var.expect_authentication_events, var.deploy_demo_controller)

  # The rule alerts on rows, and an empty period has none. `summarize` without a
  # `by` clause returns one row even for empty input, with count() and countif()
  # = 0, so that row is what triggers the alert. Adding a `by` clause would
  # silence the rule.
  # query_period limits the rows read, so the queries need no time filter.
  table_silence_query = <<-KQL
    OpenZitiEvents_CL
    | summarize Events = count()
    | where Events == 0
    | project TimeGenerated = now(), Events
  KQL

  # No authentication events includes no events at all, so this one query covers
  # both. If the Namespace column does not exist, the count is 0 and the rule
  # alerts; the query does not fail.
  authentication_silence_query = <<-KQL
    OpenZitiEvents_CL
    | summarize Events = count(), AuthenticationEvents = countif(column_ifexists("Namespace", "") == "authentication")
    | where AuthenticationEvents == 0
    | project TimeGenerated = now(), Events, AuthenticationEvents
  KQL
}

resource "azurerm_sentinel_alert_rule_scheduled" "event_silence" {
  count                      = var.enable_analytics_rules ? 1 : 0
  name                       = "openziti-event-silence-${local.suffix}"
  log_analytics_workspace_id = local.workspace_id
  display_name               = local.expect_authentication_events ? "OpenZiti authentication events silent" : "OpenZiti event table silent"
  description                = "OpenZitiEvents_CL has no ${local.expect_authentication_events ? "authentication event with a " : ""}TimeGenerated value in the last scheduled window (${var.event_silence_period}, set by event_silence_period)."
  severity                   = "Medium"
  # Equal on purpose: each run checks one whole period and runs do not overlap,
  # so each silent period raises one alert. A silence that starts just after a
  # run is reported by the run after next, up to two periods after it started.
  query_frequency   = var.event_silence_period
  query_period      = var.event_silence_period
  trigger_operator  = "GreaterThan"
  trigger_threshold = 0
  query             = local.expect_authentication_events ? local.authentication_silence_query : local.table_silence_query

  # Same ordering as the rules in sentinel.tf: the workspace must be onboarded
  # and the table must exist before Sentinel will validate the rule KQL.
  depends_on = [
    azurerm_sentinel_log_analytics_workspace_onboarding.this,
    azapi_resource.table,
  ]
}
