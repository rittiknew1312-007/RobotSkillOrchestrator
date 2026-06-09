import React, { useState, useEffect, useRef } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { io } from 'socket.io-client';
import FactoryFloor from './components/FactoryFloor';
import AgentPipeline from './components/AgentPipeline';
import TaskInput from './components/TaskInput';
import MetricsDashboard from './components/MetricsDashboard';
import LLMReasoning from './components/LLMReasoning';
import ConnectionStatus from './components/ConnectionStatus';
import './App.css';

function App() {
  const [websocket, setWebsocket] = useState(null);
  const [connected, setConnected] = useState(false);
  const [demoState, setDemoState] = useState({
    robots: [],
    agents: [],
    task: null,
    metrics: {
      tasks_completed: 15,
      success_rate: 94,
      active_robots: 4,
      avg_completion_time: 28
    }
  });
  const [reasoningHistory, setReasoningHistory] = useState([]);
  const [isProcessing, setIsProcessing] = useState(false);

  useEffect(() => {
    // Initialize WebSocket connection to FastAPI backend
    const ws = new WebSocket('ws://localhost:8000/ws/tasks/demo-task');
    
    ws.onopen = () => {
      console.log('🔌 WebSocket connected to NEURA backend');
      setConnected(true);
      setWebsocket(ws);
    };

    ws.onmessage = (event) => {
      const message = JSON.parse(event.data);
      handleWebSocketMessage(message);
    };

    ws.onclose = () => {
      console.log('❌ WebSocket disconnected');
      setConnected(false);
      setWebsocket(null);
    };

    ws.onerror = (error) => {
      console.error('🔥 WebSocket error:', error);
      setConnected(false);
    };

    return () => {
      if (ws.readyState === WebSocket.OPEN) {
        ws.close();
      }
    };
  }, []);

  const handleWebSocketMessage = (message) => {
    console.log('📨 Received:', message);
    
    switch (message.type) {
      case 'initial_state':
        setDemoState(message.data);
        break;
        
      case 'task_created':
        setDemoState(prev => ({
          ...prev,
          task: message.data
        }));
        setIsProcessing(true);
        break;
        
      case 'agent_update':
        setDemoState(prev => ({
          ...prev,
          agents: prev.agents.map(agent => 
            agent.name === message.data.agent 
              ? { ...agent, ...message.data.state }
              : agent
          )
        }));
        
        // Add reasoning to history
        if (message.data.state.reasoning) {
          setReasoningHistory(prev => [
            ...prev,
            {
              id: Date.now(),
              agent: message.data.agent,
              reasoning: message.data.state.reasoning,
              timestamp: new Date().toLocaleTimeString(),
              confidence: message.data.state.confidence || 0
            }
          ]);
        }
        break;
        
      case 'agent_complete':
        setDemoState(prev => ({
          ...prev,
          agents: prev.agents.map(agent => 
            agent.name === message.data.agent 
              ? { ...agent, ...message.data.state }
              : agent
          )
        }));
        break;
        
      case 'robot_update':
      case 'robot_position':
        setDemoState(prev => ({
          ...prev,
          robots: prev.robots.map(robot => 
            robot.id === message.data.robot_id
              ? { ...robot, ...message.data.state, position: message.data.position || robot.position }
              : robot
          )
        }));
        break;
        
      case 'task_progress':
        setDemoState(prev => ({
          ...prev,
          task: { ...prev.task, ...message.data }
        }));
        break;
        
      case 'task_completed':
        setDemoState(prev => ({
          ...prev,
          task: { ...prev.task, ...message.data },
          metrics: {
            ...prev.metrics,
            tasks_completed: prev.metrics.tasks_completed + 1
          }
        }));
        setIsProcessing(false);
        
        // Clear reasoning history after completion
        setTimeout(() => {
          setReasoningHistory([]);
        }, 3000);
        break;
        
      default:
        console.log('🤷 Unknown message type:', message.type);
    }
  };

  const handleTaskSubmit = async (instruction) => {
    try {
      // Clear previous reasoning history
      setReasoningHistory([]);
      setIsProcessing(true);
      
      // Call FastAPI REST endpoint to create task
      const response = await fetch('http://localhost:8000/api/v1/tasks', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          instruction: instruction,
          context: {}
        })
      });
      
      if (response.ok) {
        const taskData = await response.json();
        console.log('✅ Task created:', taskData);
        
        // Update UI with task info
        setDemoState(prev => ({
          ...prev,
          task: {
            id: taskData.task_id,
            instruction: instruction,
            status: 'executing',
            timestamp: new Date().toLocaleTimeString()
          }
        }));
        
        // The WebSocket will handle real-time updates
      } else {
        console.error('❌ Failed to create task:', response.statusText);
        setIsProcessing(false);
      }
    } catch (error) {
      console.error('❌ Error creating task:', error);
      setIsProcessing(false);
    }
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-900 via-blue-900 to-slate-800">
      {/* Header */}
      <header className="bg-black/20 backdrop-blur-sm border-b border-blue-500/20">
        <div className="max-w-7xl mx-auto px-6 py-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center space-x-4">
              <motion.div
                initial={{ scale: 0 }}
                animate={{ scale: 1 }}
                className="w-12 h-12 bg-gradient-to-r from-blue-500 to-purple-600 rounded-lg flex items-center justify-center"
              >
                <span className="text-2xl">🤖</span>
              </motion.div>
              <div>
                <h1 className="text-3xl font-bold text-white">
                  NEURA Multi-Agent Orchestration
                </h1>
                <p className="text-blue-200">
                  Production-Grade Robot Fleet Management System
                </p>
              </div>
            </div>
            <ConnectionStatus connected={connected} />
          </div>
        </div>
      </header>

      {/* Main Dashboard */}
      <main className="max-w-7xl mx-auto px-4 py-4 space-y-4">
        {/* Metrics Row */}
        <MetricsDashboard metrics={demoState.metrics} />

        {/* Task Input */}
        <TaskInput 
          onTaskSubmit={handleTaskSubmit}
          isProcessing={isProcessing}
          currentTask={demoState.task}
        />

        {/* Main Content Grid */}
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6 min-h-[600px]">
          {/* Factory Floor - Takes up 2 columns */}
          <div className="lg:col-span-2">
            <FactoryFloor 
              robots={demoState.robots}
              isProcessing={isProcessing}
            />
          </div>

          {/* Agent Pipeline - Takes up 1 column */}
          <div className="space-y-6">
            <AgentPipeline 
              agents={demoState.agents}
              currentTask={demoState.task}
            />
          </div>
        </div>

        {/* LLM Reasoning Panel */}
        <LLMReasoning 
          reasoningHistory={reasoningHistory}
          isVisible={reasoningHistory.length > 0}
        />
      </main>

      {/* Demo Footer */}
      <footer className="mt-12 bg-black/10 backdrop-blur-sm border-t border-blue-500/10">
        <div className="max-w-7xl mx-auto px-6 py-4 text-center">
          <p className="text-blue-200 text-sm">
            🚀 NEURA Robotics - Multi-Agent Fleet Orchestration Demo
            <span className="mx-2">•</span>
            Built with React + WebSocket + Multi-Agent AI
          </p>
        </div>
      </footer>
    </div>
  );
}

export default App;