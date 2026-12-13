# Enterprise Customer Support Agent

This agent is built using the Google Agent Development Kit (ADK).

## Architecture
- **Inquiry Classifier Node:** Routes incoming requests based on user intent.
- **Enterprise FAQ Agent:** Answers queries regarding business hours, response times, and contact information.
- **Unrelated Inquiry Node:** Politely filters out irrelevant queries.

## Evaluation
Run local evaluations using:
```bash
agents-cli eval
```
