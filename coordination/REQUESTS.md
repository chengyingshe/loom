# API requests from Examples

## Coordinator decisions

The coordinator has resolved both requests below; the Examples implementation already
matches these decisions and requires no changes:

- Parallel aggregation uses the parallel configuration's aggregation marker and the
  `join` pattern; capabilities are referenced by name through the registration
  catalog; and workflow execution supports
  `Workflow.run(..., checkpoint_store=...)`.
- `DeferredToolRequests` will be implemented by Core and exported from the `loom`
  top-level package. Its fields remain the current design-level shape:
  `requests`, `validated_args`, `pause_token`, and `resume`.
