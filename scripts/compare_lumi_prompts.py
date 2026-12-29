"""Optional paid experiment using only synthetic examples."""
import argparse
from app.operations import store,model_runtime,ui_monitoring

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--consent",action="store_true",help="Allow up to ten billed calls using fixed synthetic text.")
    a=p.parse_args()
    if not a.consent:p.error("Explicit --consent is required. No private documents will be supplied.")
    from app.llm.gateway import get_model
    from langchain_core.messages import SystemMessage,HumanMessage
    # Use the selected catalog model for each evaluation run.
    def call(prompt,question):
        run=store.new_run("evaluation","synthetic-evaluation")
        try:
            reply=model_runtime.chat_call(run,"evaluation",[SystemMessage(content=prompt),HumanMessage(content=question)],[],get_model)
            store.set_run(run,"completed")
            return reply.content
        except Exception:
            store.set_run(run,"failed")
            raise
    report=ui_monitoring.compare_prompts(call)
    print(report)

if __name__=="__main__":main()
