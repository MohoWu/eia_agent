"""
Chainlit application for the EIA Agent.
This serves as the frontend interface for interacting with the LangGraph agent.
"""

import uuid
import chainlit as cl
from langchain_core.messages import HumanMessage, AIMessage

from agent.initializer import get_agent, get_config


@cl.on_chat_start
async def on_chat_start():
    """Initialize a new chat session."""
    agent = get_agent()
    config = get_config(thread_id=cl.context.session.id)
    # config["callbacks"].append(cl.LangchainCallbackHandler())

    cl.user_session.set("agent", agent)
    cl.user_session.set("config", config)

    welcome_message = "欢迎使用环境影响评价报告生成助手！我将帮助您逐步完成报告的编写。请告诉我您要开始编写报告吗？"

    agent.update_state(config, {"messages": [AIMessage(content=welcome_message)]})

    await cl.Message(
        content=welcome_message,
        author="Assistant",
    ).send()


@cl.on_message
async def on_message(message: cl.Message):
    """Handle incoming messages from the user."""
    agent = cl.user_session.get("agent")
    config = cl.user_session.get("config")

    if not agent or not config:
        await cl.Message(
            content="错误：会话未正确初始化。请刷新页面重试。", author="Assistant"
        ).send()
        return

    # Get the current state (if any)
    try:
        # Stream the agent response asynchronously
        stream = agent.stream(
            {"messages": [HumanMessage(content=message.content)]},
            config,
            stream_mode="messages",
        )

        # Create a streaming message
        answer_msg = cl.Message(content="", author="Assistant")

        for msg, metadata in stream:
            if msg.content and not isinstance(msg, HumanMessage):
                await answer_msg.stream_token(msg.content)

        await answer_msg.send()

    except Exception as e:
        error_msg = f"处理消息时出错: {str(e)}"
        await cl.Message(content=error_msg, author="Assistant").send()
        raise
