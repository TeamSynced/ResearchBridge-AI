"""Private diagnostic events containing fixed codes only."""
import logging

_LOG = logging.getLogger('researchbridge.ai')
CODES = frozenset({
    'request_rejected', 'quota_reached', 'model_unavailable', 'service_unavailable',
    'network_failure', 'incomplete_output', 'invalid_output', 'validation_rejected',
    'local_unavailable', 'demo_expired', 'demo_disabled', 'visitor_limit',
    'deployment_limit', 'already_pending', 'storage_failure', 'ui_timeout',
    'incomplete_sentence', 'chapter_heading', 'copied_title', 'invalid_assignment',
    'missing_topics',
})


def report(code):
    # Never log exceptions, prompts, model output, URLs, or request headers.
    _LOG.warning('AI diagnostic: %s', code if code in CODES else 'invalid_output')
