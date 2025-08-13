"""Core utilities for the Quiet Protocol framework."""
import copy
from .command_utils import CommandResult


def tick(now_ms, ctx):
    """
    Advance to now_ms and process items in production/test.
    - Run all jobs from all handlers (as commands; each decides if due via db query).
    - Process incoming/unblocked: run validator command (validates, projects if valid, unblocks).
    - Params: now_ms (int; new time), ctx (context with db/registry).
    """
    ctx.time_ms = now_ms
    
    # Run all jobs (from registry; each command impl decides if action needed)
    for handler_name, handler in ctx.registry.handlers.items():
        if hasattr(handler, 'jobs'):
            for job_name in handler.jobs:
                job_func = getattr(handler, job_name, None)
                if job_func:
                    job_func(ctx)
    
    # Process incoming/unblocked (run validator command across all handlers)
    to_process = ctx.db.get('incoming_events', []) + ctx.db.get('unblocked_events', [])
    
    for event in to_process[:]:
        handler = ctx.registry.get_handler(event.get('type'))
        if handler and hasattr(handler, 'validator_command'):
            validator_func = getattr(handler, handler.validator_command, None)
            if validator_func:
                result = validator_func(ctx, event)
                
                # Handle both bool and CommandResult return types
                if isinstance(result, bool):
                    is_valid = result
                    validation_error = None
                elif isinstance(result, CommandResult):
                    is_valid = result.success
                    validation_error = result
                else:
                    is_valid = False
                    validation_error = CommandResult(False, f"Invalid validator return type: {type(result)}")
                
                # Initialize retry counts if not present
                if not hasattr(ctx, 'retry_counts'):
                    ctx.retry_counts = {}
                
                # Store validation errors for debugging
                if not hasattr(ctx, 'validation_errors'):
                    ctx.validation_errors = {}
                    
                if not is_valid:
                    event_id = event.get('id', 'anon')
                    ctx.retry_counts[event_id] = ctx.retry_counts.get(event_id, 0) + 1
                    
                    # Store the validation error
                    if validation_error:
                        ctx.validation_errors[event_id] = validation_error.to_dict()
                    
                    if 'blocked_events' not in ctx.db:
                        ctx.db['blocked_events'] = []
                    if event not in ctx.db['blocked_events']:
                        ctx.db['blocked_events'].append(event)
                
                # Remove from incoming/unblocked
                if event in ctx.db.get('incoming_events', []):
                    ctx.db['incoming_events'].remove(event)
                elif event in ctx.db.get('unblocked_events', []):
                    ctx.db['unblocked_events'].remove(event)
                
                # Add to valid events if valid
                if is_valid:
                    if 'valid_events' not in ctx.db:
                        ctx.db['valid_events'] = []
                    ctx.db['valid_events'].append(event)


class MockUdpTransport:
    """Mock UDP transport for testing."""
    
    def __init__(self, packet_loss=0.0, latency_ms_range=(0, 100)):
        self.packet_loss = packet_loss
        self.latency_range = latency_ms_range
    
    def simulate_tick(self, db, current_ms):
        """Drain outgoing_events if due <= current_ms, apply loss/latency, add to incoming with received_at."""
        import random
        
        outgoing = db.get('outgoing_events', [])[:]
        to_send = [e for e in outgoing if e.get('due_ms', 0) <= current_ms]
        db['outgoing_events'] = [e for e in outgoing if e not in to_send]
        
        for event in to_send:
            if random.random() < self.packet_loss:
                continue  # Dropped
            
            # Strip transport metadata
            event = copy.deepcopy(event)
            event.pop('destination_ip', None)
            event.pop('destination_port', None)
            event.pop('due_ms', None)
            
            # Apply latency
            latency = random.randint(*self.latency_range)
            event['received_at_ms'] = current_ms + latency
            
            db.setdefault('incoming_events', []).append(event)