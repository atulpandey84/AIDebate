# LLM Debate: Multi-Model Interaction via NVIDIA API

This script allows two LLMs (e.g., GPT-OSS and Gemma) hosted on NVIDIA's API to engage in a debate. They argue over a given topic for a specified number of turns, and then one of the models provides a final synthesis of the "best decision" based on the conversation.

## Prerequisites

- **Python 3.x**
- **NVIDIA API Keys**.

## Installation

1. Install the required Python library:
   ```bash
   pip install openai
Usage
Set your NVIDIA API keys as environment variables:

export NVIDIA_API_KEY_1='your-key-1'
export NVIDIA_API_KEY_2='your-key-2'
Run the script:

python3 debate.py --topic "Is remote work better than in-office work?" --turns 3
Arguments
--topic: The subject of the debate (required).
--turns: Number of interaction cycles (default: 3).
--model-1: The first model to use (default: openai/gpt-oss-120b).
--model-2: The second model to use (default: google/gemma-2-2b-it).
How it works
The script initializes two OpenAI clients pointing to the NVIDIA base URL (https://integrate.api.nvidia.com/v1).
It starts a loop where the two models take turns responding to each other's arguments.
The conversation history is maintained via a transcript to provide context for each model while preserving correct role assignment.
If a model provides reasoning_content, it is printed along with the response.
After the turns are completed, a model acts as a synthesizer to provide a final, balanced conclusion.
