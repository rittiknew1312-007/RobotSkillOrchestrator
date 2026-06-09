import React from 'react';
import { motion } from 'framer-motion';

const AgentPipeline = ({ agents, currentTask }) => {
  const getAgentIcon = (name) => {
    const icons = {
      'Orchestrator': '🎯',
      'Perception': '👁️',
      'Planning': '🧠',
      'Skill Discovery': '🔍',
      'Safety': '🛡️',
      'Execution': '⚡',
      'Feedback': '📊'
    };
    return icons[name] || '🤖';
  };

  return (
    <div className="bg-black/20 backdrop-blur-sm rounded-xl p-4 border border-blue-500/20 h-full">
      <div className="flex items-center justify-between mb-4">
        <h3 className="text-lg font-bold text-white">🧠 Agent Pipeline</h3>
        <div className="text-xs text-blue-200">
          {agents.filter(a => a.status === 'processing').length} active
        </div>
      </div>
      
      {/* Ultra Compact Agent Grid */}
      <div className="space-y-2 mb-4">
        {agents.map((agent, index) => (
          <motion.div
            key={agent.name}
            initial={{ scale: 0.9, opacity: 0 }}
            animate={{ scale: 1, opacity: 1 }}
            transition={{ delay: index * 0.05 }}
            className={`p-2 rounded-lg border transition-all duration-300 hover:scale-[1.02] ${
              agent.status === 'processing' 
                ? 'bg-yellow-500/10 border-yellow-500/40 shadow-yellow-500/20 shadow-lg'
                : agent.status === 'completed'
                ? 'bg-green-500/10 border-green-500/40'
                : 'bg-slate-800/30 border-slate-600/30'
            }`}
          >
            <div className="flex items-center justify-between">
              <div className="flex items-center space-x-2">
                <span className="text-base">{getAgentIcon(agent.name)}</span>
                <div>
                  <span className="font-medium text-white text-xs">{agent.name}</span>
                  {agent.confidence > 0 && (
                    <span className="text-xs text-blue-300 ml-2">
                      {(agent.confidence * 100).toFixed(0)}%
                    </span>
                  )}
                </div>
              </div>
              <div className="flex items-center space-x-2">
                {/* Progress Bar for Processing */}
                {agent.status === 'processing' && (
                  <div className="w-12 bg-gray-700 rounded-full h-1">
                    <motion.div
                      className="bg-yellow-400 h-1 rounded-full"
                      initial={{ width: 0 }}
                      animate={{ width: `${agent.progress || 50}%` }}
                      transition={{ duration: 0.5 }}
                    />
                  </div>
                )}
                
                {/* Status Indicator */}
                <div className={`w-2 h-2 rounded-full ${
                  agent.status === 'idle' ? 'bg-gray-500' :
                  agent.status === 'processing' ? 'bg-yellow-500 animate-pulse' :
                  'bg-green-500'
                }`} />
              </div>
            </div>
            
            {/* Compact Reasoning - Only for processing agents */}
            {agent.status === 'processing' && agent.reasoning && (
              <p className="text-xs text-blue-200 mt-1 truncate">
                {agent.reasoning}
              </p>
            )}
          </motion.div>
        ))}
      </div>
      
      {/* Current Task Summary - Compact */}
      {currentTask && (
        <div className="p-3 bg-blue-500/10 border border-blue-500/30 rounded-lg">
          <div className="flex items-center justify-between mb-2">
            <h4 className="font-medium text-white text-sm">🎯 Active Task</h4>
            <span className={`px-2 py-0.5 rounded text-xs ${
              currentTask.status === 'processing' ? 'bg-yellow-500/20 text-yellow-300' :
              currentTask.status === 'completed' ? 'bg-green-500/20 text-green-300' :
              'bg-gray-500/20 text-gray-300'
            }`}>
              {currentTask.status}
            </span>
          </div>
          <p className="text-xs text-blue-200 mb-2 line-clamp-2">"{currentTask.instruction}"</p>
          
          {/* Overall Progress */}
          <div className="space-y-1">
            <div className="flex justify-between text-xs">
              <span className="text-gray-400">Progress</span>
              <span className="text-blue-300">{currentTask.progress || 0}%</span>
            </div>
            <div className="w-full bg-gray-700 rounded-full h-2">
              <motion.div
                className="bg-gradient-to-r from-blue-500 to-green-500 h-2 rounded-full"
                initial={{ width: 0 }}
                animate={{ width: `${currentTask.progress || 0}%` }}
                transition={{ duration: 0.5 }}
              />
            </div>
          </div>
        </div>
      )}

      {/* Pipeline Status Summary */}
      <div className="mt-4 grid grid-cols-3 gap-2 text-xs">
        <div className="text-center p-2 bg-slate-800/30 rounded">
          <div className="text-green-300 font-medium">
            {agents.filter(a => a.status === 'completed').length}
          </div>
          <div className="text-gray-400">Completed</div>
        </div>
        <div className="text-center p-2 bg-slate-800/30 rounded">
          <div className="text-yellow-300 font-medium">
            {agents.filter(a => a.status === 'processing').length}
          </div>
          <div className="text-gray-400">Processing</div>
        </div>
        <div className="text-center p-2 bg-slate-800/30 rounded">
          <div className="text-gray-300 font-medium">
            {agents.filter(a => a.status === 'idle').length}
          </div>
          <div className="text-gray-400">Idle</div>
        </div>
      </div>
    </div>
  );
};

export default AgentPipeline;