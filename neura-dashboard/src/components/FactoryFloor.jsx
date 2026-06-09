import React from 'react';
import { motion } from 'framer-motion';

const FactoryFloor = ({ robots, isProcessing }) => {
  const gridCols = 12;
  const gridRows = 6;
  
  // Modern factory layout with clear workflow zones
  const factoryZones = {
    // Storage Zone (Left side - Blue theme)
    'storage': {
      positions: ['10', '11', '20', '21', '30', '31', '40', '41'],
      label: 'Storage\nZone',
      type: 'storage',
      icon: '📦',
      color: 'from-blue-400/30 to-blue-600/30',
      border: 'border-blue-400/60'
    },
    
    // Manufacturing Zone (Center - Orange theme)
    'manufacturing': {
      positions: ['33', '34', '35', '43', '44', '45', '53', '54', '55'],
      label: 'Manufacturing\nZone',
      type: 'manufacturing',
      icon: '🏭',
      color: 'from-orange-400/30 to-orange-600/30',
      border: 'border-orange-400/60'
    },
    
    // Quality Control Zone (Top center - Purple theme)
    'quality': {
      positions: ['4', '5', '14', '15'],
      label: 'Quality\nControl',
      type: 'quality',
      icon: '🔍',
      color: 'from-purple-400/30 to-purple-600/30',
      border: 'border-purple-400/60'
    },
    
    // Packaging Zone (Right side - Green theme)
    'packaging': {
      positions: ['17', '18', '27', '28', '37', '38', '47', '48'],
      label: 'Packaging\nZone',
      type: 'packaging',
      icon: '📋',
      color: 'from-green-400/30 to-green-600/30',
      border: 'border-green-400/60'
    },
    
    // Logistics Zone (Bottom - Yellow theme)
    'logistics': {
      positions: ['60', '61', '62', '63', '64', '65', '66', '67'],
      label: 'Shipping\n& Logistics',
      type: 'logistics',
      icon: '🚚',
      color: 'from-yellow-400/30 to-yellow-600/30',
      border: 'border-yellow-400/60'
    }
  };

  // Convert zones to position map for easier lookup
  const positionMap = {};
  Object.entries(factoryZones).forEach(([zoneKey, zone]) => {
    zone.positions.forEach(pos => {
      positionMap[pos] = { ...zone, zoneKey };
    });
  });

  // Define specific workstations within zones
  const workstations = {
    '11': { name: 'Shelf-A1', icon: '📦' },
    '21': { name: 'Shelf-A2', icon: '📦' },
    '31': { name: 'Shelf-A3', icon: '📦' },
    '41': { name: 'Shelf-A4', icon: '📦' },
    '5': { name: 'QC-Lab', icon: '🔍' },
    '15': { name: 'Test-Station', icon: '⚗️' },
    '34': { name: 'Assembly-1', icon: '🔧' },
    '44': { name: 'Assembly-2', icon: '🔧' },
    '54': { name: 'Assembly-3', icon: '🔧' },
    '18': { name: 'Pack-1', icon: '📋' },
    '28': { name: 'Pack-2', icon: '📋' },
    '38': { name: 'Pack-3', icon: '📋' },
    '62': { name: 'Dock-A', icon: '🚛' },
    '64': { name: 'Dock-B', icon: '🚛' },
    '66': { name: 'Dock-C', icon: '🚛' },
  };

  const getRobotIcon = (type) => {
    switch (type) {
      case 'mobile': return '🚁';
      case 'cobot': return '🦾';
      case 'mobile_manipulator': return '🚚';
      case 'humanoid': return '🤖';
      default: return '⚡';
    }
  };

  const getLocationStyle = (type) => {
    switch(type) {
      case 'shelf': return 'bg-green-500/30 border-green-500/50';
      case 'station': return 'bg-blue-500/30 border-blue-500/50';
      case 'qc': return 'bg-purple-500/30 border-purple-500/50';
      case 'assembly': return 'bg-orange-500/30 border-orange-500/50';
      case 'conveyor': return 'bg-yellow-500/30 border-yellow-500/50';
      default: return 'bg-slate-700/30 border-slate-600/30';
    }
  };

  const getStatusColor = (status) => {
    switch (status) {
      case 'idle': return 'from-green-400 to-green-600';
      case 'moving': return 'from-blue-400 to-blue-600';
      case 'picking': return 'from-yellow-400 to-yellow-600';
      case 'patrol': return 'from-purple-400 to-purple-600';
      default: return 'from-gray-400 to-gray-600';
    }
  };

  return (
    <div className="bg-black/20 backdrop-blur-sm rounded-xl p-4 border border-blue-500/20">
      <div className="flex items-center justify-between mb-4">
        <h3 className="text-lg font-bold text-white">🏭 Smart Factory Floor</h3>
        <div className="text-sm text-blue-200">
          {robots.filter(r => r.status !== 'idle').length} / {robots.length} robots active
        </div>
      </div>
      
      {/* Modern Factory Grid */}
      <div 
        className="grid gap-1 bg-slate-800/50 rounded-lg p-4 mb-4"
        style={{ 
          gridTemplateColumns: `repeat(${gridCols}, minmax(0, 1fr))`,
          aspectRatio: `${gridCols}/${gridRows}`
        }}
      >
        {Array.from({ length: gridCols * gridRows }, (_, i) => {
          const x = i % gridCols;
          const y = Math.floor(i / gridCols);
          const positionKey = i.toString();
          const zone = positionMap[positionKey];
          const workstation = workstations[positionKey];
          const robot = robots.find(r => r.position?.x === x && r.position?.y === y);
          
          return (
            <motion.div
              key={i}
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              transition={{ delay: i * 0.01 }}
              className={`aspect-square rounded border relative flex items-center justify-center transition-all duration-200 hover:scale-105 ${
                zone 
                  ? `bg-gradient-to-br ${zone.color} ${zone.border} border-2` 
                  : 'bg-slate-700/20 border-slate-600/30 border'
              }`}
              title={
                workstation ? workstation.name :
                zone ? `${zone.label.replace('\n', ' ')} - Position (${x},${y})` :
                `Empty Space (${x},${y})`
              }
            >
              {/* Zone Background Pattern */}
              {zone && !workstation && !robot && (
                <div className="absolute inset-0 flex items-center justify-center opacity-40">
                  <span className="text-lg">{zone.icon}</span>
                </div>
              )}
              
              {/* Workstation */}
              {workstation && (
                <div className="absolute inset-0 flex flex-col items-center justify-center">
                  <div className="text-base mb-0.5">{workstation.icon}</div>
                  <div className="text-[8px] font-bold text-white bg-black/80 px-1 rounded leading-tight">
                    {workstation.name.split('-')[0]}
                  </div>
                </div>
              )}
              
              {/* Robot */}
              {robot && (
                <motion.div
                  key={robot.id}
                  initial={{ scale: 0, rotate: -180 }}
                  animate={{ scale: 1, rotate: 0 }}
                  className={`absolute inset-0 bg-gradient-to-r ${getStatusColor(robot.status)} rounded flex items-center justify-center text-lg z-20 border-2 border-white/70 shadow-lg`}
                  title={`${robot.name} - ${robot.status} (${robot.battery}%)`}
                  whileHover={{ scale: 1.1 }}
                >
                  {getRobotIcon(robot.type)}
                </motion.div>
              )}

              {/* Zone Label (for zone centers) */}
              {zone && ['34', '5', '18', '11', '64'].includes(positionKey) && (
                <div className="absolute -top-2 left-1/2 transform -translate-x-1/2 text-[8px] font-bold text-white bg-black/80 px-1 rounded whitespace-nowrap">
                  {zone.label.split('\n')[0]}
                </div>
              )}
            </motion.div>
          );
        })}
      </div>

      {/* Modern Legend */}
      <div className="grid grid-cols-5 gap-2 text-xs mb-4">
        <div className="flex items-center space-x-1">
          <div className="w-3 h-3 bg-gradient-to-r from-blue-400/30 to-blue-600/30 border border-blue-400/60 rounded"></div>
          <span className="text-blue-300">Storage</span>
        </div>
        <div className="flex items-center space-x-1">
          <div className="w-3 h-3 bg-gradient-to-r from-orange-400/30 to-orange-600/30 border border-orange-400/60 rounded"></div>
          <span className="text-orange-300">Mfg</span>
        </div>
        <div className="flex items-center space-x-1">
          <div className="w-3 h-3 bg-gradient-to-r from-purple-400/30 to-purple-600/30 border border-purple-400/60 rounded"></div>
          <span className="text-purple-300">QC</span>
        </div>
        <div className="flex items-center space-x-1">
          <div className="w-3 h-3 bg-gradient-to-r from-green-400/30 to-green-600/30 border border-green-400/60 rounded"></div>
          <span className="text-green-300">Pack</span>
        </div>
        <div className="flex items-center space-x-1">
          <div className="w-3 h-3 bg-gradient-to-r from-yellow-400/30 to-yellow-600/30 border border-yellow-400/60 rounded"></div>
          <span className="text-yellow-300">Ship</span>
        </div>
      </div>

      {/* Compact Robot Status Cards */}
      <div className="grid grid-cols-2 gap-2">
        {robots.map(robot => (
          <motion.div 
            key={robot.id} 
            className="flex items-center justify-between bg-slate-800/40 p-2 rounded-lg border border-slate-600/30"
            whileHover={{ scale: 1.02, backgroundColor: 'rgba(30, 41, 59, 0.6)' }}
          >
            <div className="flex items-center space-x-2">
              <span className="text-lg">{getRobotIcon(robot.type)}</span>
              <div>
                <div className="text-white font-medium text-sm">{robot.name.split('-')[0]}</div>
                <div className="text-gray-400 text-xs">{robot.type}</div>
              </div>
            </div>
            <div className="flex flex-col items-end">
              <span className={`px-2 py-0.5 rounded text-xs font-medium ${
                robot.status === 'idle' ? 'bg-green-500/20 text-green-300' :
                robot.status === 'moving' ? 'bg-blue-500/20 text-blue-300' :
                robot.status === 'picking' ? 'bg-yellow-500/20 text-yellow-300' :
                'bg-purple-500/20 text-purple-300'
              }`}>
                {robot.status}
              </span>
              <div className="text-gray-400 text-xs mt-1">🔋 {robot.battery}%</div>
            </div>
          </motion.div>
        ))}
      </div>
    </div>
  );
};

export default FactoryFloor;