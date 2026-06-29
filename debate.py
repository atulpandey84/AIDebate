import os
import argparse
from openai import OpenAI

def main():
    parser = argparse.ArgumentParser(description="A debate between two LLMs via NVIDIA API.")
    parser.add_argument("--topic", type=str, required=True, help="The topic for the debate.")
    parser.add_argument("--turns", type=int, default=3, help="Number of debate turns.")
    parser.add_argument("--model-1", type=str, default="openai/gpt-oss-120b", help="The first model to use.")
    parser.add_argument("--model-2", type=str, default="google/gemma-2-2b-it", help="The second model to use.")
    args = parser.parse_args()

    # Get API keys from environment variables with fallbacks to provided keys
    key1 = os.getenv("NVIDIA_API_KEY_1", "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")
    key2 = os.getenv("NVIDIA_API_KEY_2", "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")

    # Initialize two separate clients
    client1 = OpenAI(base_url="https://integrate.api.nvidia.com/v1", api_key=key1)
    client2 = OpenAI(base_url="https://integrate.api.nvidia.com/v1", api_key=key2)

    system_msg = f"You are participating in a debate on the topic: {args.topic}. Be concise and persuasive."

    # We maintain a neutral transcript to avoid role confusion between different models
    transcript = [
        {"speaker": "User", "content": f"Start the debate on the topic: {args.topic}"}
    ]

    print(f"\n--- Starting Debate on: {args.topic} ---\n")
    
    for i in range(args.turns):
        print(f"--- Turn {i+1} ---")
        
        # Model 1's turn
        print(f"{args.model_1} is thinking...")
        m1_history = [{"role": "system", "content": system_msg}]
        for m in transcript:
            role = "assistant" if m["speaker"] == "Model1" else "user"
            m1_history.append({"role": role, "content": m["content"]})
            
        try:
            completion = client1.chat.completions.create(
                model=args.model_1,
                messages=m1_history,
                temperature=1,
                top_p=1,
                max_tokens=4096,
                stream=False
            )
            
            reasoning = getattr(completion.choices[0].message, "reasoning_content", None)
            if reasoning:
                print(f"[Reasoning]: {reasoning}\n")
            
            resp_text = completion.choices[0].message.content
            print(f"Model 1 ({args.model_1}): {resp_text}\n")
            transcript.append({"speaker": "Model1", "content": resp_text})
        except Exception as e:
            print(f"Error communicating with {args.model_1}: {e}")
            break

        # Model 2's turn
        print(f"{args.model_2} is thinking...")
        m2_history = [{"role": "system", "content": system_msg}]
        for m in transcript:
            role = "assistant" if m["speaker"] == "Model2" else "user"
            m2_history.append({"role": role, "content": m["content"]})

        try:
            completion = client2.chat.completions.create(
                model=args.model_2,
                messages=m2_history,
                temperature=0.2,
                top_p=0.7,
                max_tokens=1024,
                stream=False
            )
            
            reasoning = getattr(completion.choices[0].message, "reasoning_content", None)
            if reasoning:
                print(f"[Reasoning]: {reasoning}\n")

            resp_text = completion.choices[0].message.content
            print(f"Model 2 ({args.model_2}): {resp_text}\n")
            transcript.append({"speaker": "Model2", "content": resp_text})
        except Exception as e:
            print(f"Error communicating with {args.model_2}: {e}")
            break

    # Synthesis / Best Decision
    print("--- Final Synthesis ---")
    synthesis_history = [{"role": "system", "content": "You are a judge. Based on the debate above, what is the best decision or conclusion? Provide a balanced summary."}]
    for m in transcript:
        synthesis_history.append({"role": "user", "content": f"[{m['speaker']}]: {m['content']}"})
    
    print(f"Synthesizing final result with {args.model_1}...")
    try:
        final_response = client1.chat.completions.create(
            model=args.model_1,
            messages=synthesis_history
        )
        print(f"\nFinal Result:\n{final_response.choices[0].message.content}")
    except Exception as e:
        print(f"Error during final synthesis: {e}")

if __name__ == "__main__":
    main()
