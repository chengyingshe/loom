# API requests from Examples

- `03_research_workflow.py` currently needs a stable public workflow vocabulary for parallel branches, join markers, registered search/fetch/publish capabilities, and `Workflow.run(..., checkpoint_store=...)`. Please confirm final names before implementing compatibility shims.
- Approval resume needs a documented result type and public import for `DeferredToolRequests`; the example currently uses the design-level shape (`requests`, `validated_args`, `pause_token`, `resume`).
