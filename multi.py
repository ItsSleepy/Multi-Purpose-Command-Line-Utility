#!/usr/bin/env python3
"""
Multi-Purpose Command-Line Utility
A comprehensive CLI tool featuring file organization, calculations, and task management.

Usage:
    python multi.py files organize [directory] [--by-type/--by-date/--by-size] [--preview]
    python multi.py files clean [directory] [--empty-dirs] [--duplicates] [--preview]
    python multi.py files find [pattern] [directory] [--type] [--size]
    python multi.py calc [expression] [--precision] [--history]
    python multi.py tasks add [task] [--priority] [--due]
    python multi.py tasks list [--filter] [--sort]
    python multi.py tasks complete [id]
    python multi.py tasks remove [id]
    python multi.py system info [--detailed]
    python multi.py system cleanup [--logs] [--temp] [--preview]

Author: GitHub Copilot
Version: 1.0.0
"""

import argparse
import os
import sys
import json
import shutil
import hashlib
import glob
import re
import math
import datetime
import platform
import psutil
from pathlib import Path
from collections import defaultdict, Counter
from typing import List, Dict, Any, Optional
import tempfile

# Configuration
CONFIG_DIR = Path.home() / '.multi_cli'
TASKS_FILE = CONFIG_DIR / 'tasks.json'
CALC_HISTORY_FILE = CONFIG_DIR / 'calc_history.json'
CONFIG_FILE = CONFIG_DIR / 'config.json'

# Ensure config directory exists
CONFIG_DIR.mkdir(exist_ok=True)

class Colors:
    """ANSI color codes for terminal output"""
    RED = '\033[91m'
    GREEN = '\033[92m'
    YELLOW = '\033[93m'
    BLUE = '\033[94m'
    MAGENTA = '\033[95m'
    CYAN = '\033[96m'
    WHITE = '\033[97m'
    BOLD = '\033[1m'
    UNDERLINE = '\033[4m'
    END = '\033[0m'
    
    @classmethod
    def disable(cls):
        """Disable colors for non-terminal output"""
        cls.RED = cls.GREEN = cls.YELLOW = cls.BLUE = ''
        cls.MAGENTA = cls.CYAN = cls.WHITE = cls.BOLD = ''
        cls.UNDERLINE = cls.END = ''

class FileOrganizer:
    """Advanced file organization utility"""
    
    def __init__(self):
        self.file_types = {
            'documents': ['.pdf', '.doc', '.docx', '.txt', '.rtf', '.odt'],
            'images': ['.jpg', '.jpeg', '.png', '.gif', '.bmp', '.svg', '.tiff'],
            'videos': ['.mp4', '.avi', '.mkv', '.mov', '.wmv', '.flv', '.webm'],
            'audio': ['.mp3', '.wav', '.flac', '.aac', '.ogg', '.wma'],
            'archives': ['.zip', '.rar', '.7z', '.tar', '.gz', '.bz2'],
            'code': ['.py', '.js', '.html', '.css', '.cpp', '.java', '.c'],
            'spreadsheets': ['.xlsx', '.xls', '.csv', '.ods'],
            'presentations': ['.ppt', '.pptx', '.odp']
        }
    
    def organize_by_type(self, directory: str, preview: bool = False) -> Dict[str, List[str]]:
        """Organize files by their type/extension"""
        directory = Path(directory)
        if not directory.exists():
            raise FileNotFoundError(f"Directory {directory} does not exist")
        
        operations = defaultdict(list)
        
        for file_path in directory.iterdir():
            if file_path.is_file():
                file_type = self._get_file_type(file_path.suffix.lower())
                target_dir = directory / file_type
                
                if not preview:
                    target_dir.mkdir(exist_ok=True)
                    shutil.move(str(file_path), str(target_dir / file_path.name))
                
                operations[file_type].append(file_path.name)
        
        return dict(operations)
    
    def organize_by_date(self, directory: str, preview: bool = False) -> Dict[str, List[str]]:
        """Organize files by creation/modification date"""
        directory = Path(directory)
        operations = defaultdict(list)
        
        for file_path in directory.iterdir():
            if file_path.is_file():
                # Get file modification time
                mtime = datetime.datetime.fromtimestamp(file_path.stat().st_mtime)
                date_folder = mtime.strftime('%Y-%m-%d')
                target_dir = directory / date_folder
                
                if not preview:
                    target_dir.mkdir(exist_ok=True)
                    shutil.move(str(file_path), str(target_dir / file_path.name))
                
                operations[date_folder].append(file_path.name)
        
        return dict(operations)
    
    def organize_by_size(self, directory: str, preview: bool = False) -> Dict[str, List[str]]:
        """Organize files by size categories"""
        directory = Path(directory)
        operations = defaultdict(list)
        
        size_categories = {
            'tiny': (0, 1024),           # < 1KB
            'small': (1024, 1024*1024),  # 1KB - 1MB
            'medium': (1024*1024, 50*1024*1024),  # 1MB - 50MB
            'large': (50*1024*1024, float('inf'))  # > 50MB
        }
        
        for file_path in directory.iterdir():
            if file_path.is_file():
                size = file_path.stat().st_size
                category = self._get_size_category(size, size_categories)
                target_dir = directory / category
                
                if not preview:
                    target_dir.mkdir(exist_ok=True)
                    shutil.move(str(file_path), str(target_dir / file_path.name))
                
                operations[category].append(f"{file_path.name} ({self._format_size(size)})")
        
        return dict(operations)
    
    def clean_directory(self, directory: str, empty_dirs: bool = False, 
                       duplicates: bool = False, preview: bool = False) -> Dict[str, List[str]]:
        """Clean directory by removing empty directories and/or duplicates"""
        directory = Path(directory)
        operations = defaultdict(list)
        
        if empty_dirs:
            empty_directories = self._find_empty_directories(directory)
            for empty_dir in empty_directories:
                if not preview:
                    try:
                        empty_dir.rmdir()
                        operations['removed_empty_dirs'].append(str(empty_dir))
                    except OSError:
                        operations['failed_to_remove'].append(str(empty_dir))
                else:
                    operations['empty_dirs_to_remove'].append(str(empty_dir))
        
        if duplicates:
            duplicate_files = self._find_duplicates(directory)
            for original, duplicates_list in duplicate_files.items():
                for duplicate in duplicates_list:
                    if not preview:
                        try:
                            duplicate.unlink()
                            operations['removed_duplicates'].append(str(duplicate))
                        except OSError:
                            operations['failed_to_remove'].append(str(duplicate))
                    else:
                        operations['duplicates_to_remove'].append(str(duplicate))
        
        return dict(operations)
    
    def find_files(self, pattern: str, directory: str, file_type: str = None, 
                   min_size: int = None, max_size: int = None) -> List[Dict[str, Any]]:
        """Find files matching specific criteria"""
        directory = Path(directory)
        results = []
        
        # Use glob pattern matching
        if '*' in pattern or '?' in pattern:
            matches = directory.glob(f"**/{pattern}")
        else:
            # Use regex for more complex patterns
            regex = re.compile(pattern, re.IGNORECASE)
            matches = [f for f in directory.rglob("*") if regex.search(f.name)]
        
        for file_path in matches:
            if file_path.is_file():
                stat = file_path.stat()
                
                # Apply filters
                if file_type and not file_path.suffix.lower() in self.file_types.get(file_type, []):
                    continue
                if min_size and stat.st_size < min_size:
                    continue
                if max_size and stat.st_size > max_size:
                    continue
                
                results.append({
                    'path': str(file_path),
                    'size': stat.st_size,
                    'modified': datetime.datetime.fromtimestamp(stat.st_mtime).isoformat(),
                    'type': self._get_file_type(file_path.suffix.lower())
                })
        
        return results
    
    def _get_file_type(self, extension: str) -> str:
        """Get file type category from extension"""
        for category, extensions in self.file_types.items():
            if extension in extensions:
                return category
        return 'other'
    
    def _get_size_category(self, size: int, categories: Dict[str, tuple]) -> str:
        """Get size category for a file size"""
        for category, (min_size, max_size) in categories.items():
            if min_size <= size < max_size:
                return category
        return 'large'
    
    def _format_size(self, size: int) -> str:
        """Format file size in human-readable format"""
        for unit in ['B', 'KB', 'MB', 'GB']:
            if size < 1024:
                return f"{size:.1f}{unit}"
            size /= 1024
        return f"{size:.1f}TB"
    
    def _find_empty_directories(self, directory: Path) -> List[Path]:
        """Find all empty directories"""
        empty_dirs = []
        for dir_path in directory.rglob("*"):
            if dir_path.is_dir() and not any(dir_path.iterdir()):
                empty_dirs.append(dir_path)
        return empty_dirs
    
    def _find_duplicates(self, directory: Path) -> Dict[Path, List[Path]]:
        """Find duplicate files based on content hash"""
        file_hashes = defaultdict(list)
        
        for file_path in directory.rglob("*"):
            if file_path.is_file():
                file_hash = self._get_file_hash(file_path)
                file_hashes[file_hash].append(file_path)
        
        # Return only groups with duplicates
        return {files[0]: files[1:] for files in file_hashes.values() if len(files) > 1}
    
    def _get_file_hash(self, file_path: Path) -> str:
        """Calculate MD5 hash of file content"""
        hash_md5 = hashlib.md5()
        try:
            with open(file_path, "rb") as f:
                for chunk in iter(lambda: f.read(4096), b""):
                    hash_md5.update(chunk)
        except (IOError, OSError):
            return f"error_{file_path.name}"
        return hash_md5.hexdigest()

class Calculator:
    """Advanced calculator with history and multiple functions"""
    
    def __init__(self):
        self.history = self._load_history()
        self.functions = {
            'sin': math.sin, 'cos': math.cos, 'tan': math.tan,
            'asin': math.asin, 'acos': math.acos, 'atan': math.atan,
            'log': math.log, 'log10': math.log10, 'sqrt': math.sqrt,
            'exp': math.exp, 'abs': abs, 'ceil': math.ceil,
            'floor': math.floor, 'round': round, 'pi': math.pi,
            'e': math.e, 'pow': pow, 'factorial': math.factorial
        }
    
    def evaluate(self, expression: str, precision: int = 10) -> Dict[str, Any]:
        """Evaluate mathematical expression"""
        try:
            # Clean and prepare expression
            expression = expression.replace('^', '**')  # Support ^ for power
            
            # Create safe namespace
            safe_dict = {
                "__builtins__": {},
                **self.functions
            }
            
            # Evaluate expression
            result = eval(expression, safe_dict)
            
            # Format result based on precision
            if isinstance(result, float):
                if precision == 0:
                    result = int(result)
                else:
                    result = round(result, precision)
            
            # Add to history
            calculation = {
                'expression': expression,
                'result': result,
                'timestamp': datetime.datetime.now().isoformat()
            }
            self.history.append(calculation)
            self._save_history()
            
            return {
                'success': True,
                'expression': expression,
                'result': result,
                'formatted': str(result)
            }
            
        except Exception as e:
            return {
                'success': False,
                'expression': expression,
                'error': str(e)
            }
    
    def get_history(self, limit: int = 10) -> List[Dict[str, Any]]:
        """Get calculation history"""
        return self.history[-limit:] if limit else self.history
    
    def clear_history(self):
        """Clear calculation history"""
        self.history = []
        self._save_history()
    
    def _load_history(self) -> List[Dict[str, Any]]:
        """Load calculation history from file"""
        try:
            if CALC_HISTORY_FILE.exists():
                with open(CALC_HISTORY_FILE, 'r') as f:
                    return json.load(f)
        except (json.JSONDecodeError, IOError):
            pass
        return []
    
    def _save_history(self):
        """Save calculation history to file"""
        try:
            with open(CALC_HISTORY_FILE, 'w') as f:
                json.dump(self.history[-100:], f, indent=2)  # Keep last 100
        except IOError:
            pass

class TaskManager:
    """Simple task management system"""
    
    def __init__(self):
        self.tasks = self._load_tasks()
        self.next_id = max([t['id'] for t in self.tasks], default=0) + 1
    
    def add_task(self, description: str, priority: str = 'medium', 
                 due_date: str = None) -> Dict[str, Any]:
        """Add a new task"""
        task = {
            'id': self.next_id,
            'description': description,
            'priority': priority.lower(),
            'due_date': due_date,
            'completed': False,
            'created': datetime.datetime.now().isoformat(),
            'completed_date': None
        }
        
        self.tasks.append(task)
        self.next_id += 1
        self._save_tasks()
        
        return task
    
    def list_tasks(self, filter_status: str = 'all', sort_by: str = 'created') -> List[Dict[str, Any]]:
        """List tasks with filtering and sorting"""
        tasks = self.tasks.copy()
        
        # Apply filters
        if filter_status == 'pending':
            tasks = [t for t in tasks if not t['completed']]
        elif filter_status == 'completed':
            tasks = [t for t in tasks if t['completed']]
        elif filter_status == 'overdue':
            now = datetime.datetime.now()
            tasks = [t for t in tasks if not t['completed'] and t['due_date'] and 
                    datetime.datetime.fromisoformat(t['due_date']) < now]
        
        # Apply sorting
        if sort_by == 'priority':
            priority_order = {'high': 0, 'medium': 1, 'low': 2}
            tasks.sort(key=lambda x: priority_order.get(x['priority'], 1))
        elif sort_by == 'due_date':
            tasks.sort(key=lambda x: x['due_date'] or '9999-12-31')
        elif sort_by == 'created':
            tasks.sort(key=lambda x: x['created'])
        
        return tasks
    
    def complete_task(self, task_id: int) -> bool:
        """Mark task as completed"""
        for task in self.tasks:
            if task['id'] == task_id:
                task['completed'] = True
                task['completed_date'] = datetime.datetime.now().isoformat()
                self._save_tasks()
                return True
        return False
    
    def remove_task(self, task_id: int) -> bool:
        """Remove task"""
        for i, task in enumerate(self.tasks):
            if task['id'] == task_id:
                del self.tasks[i]
                self._save_tasks()
                return True
        return False
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get task statistics"""
        total = len(self.tasks)
        completed = sum(1 for t in self.tasks if t['completed'])
        pending = total - completed
        
        priority_counts = Counter(t['priority'] for t in self.tasks if not t['completed'])
        
        return {
            'total': total,
            'completed': completed,
            'pending': pending,
            'by_priority': dict(priority_counts)
        }
    
    def _load_tasks(self) -> List[Dict[str, Any]]:
        """Load tasks from file"""
        try:
            if TASKS_FILE.exists():
                with open(TASKS_FILE, 'r') as f:
                    return json.load(f)
        except (json.JSONDecodeError, IOError):
            pass
        return []
    
    def _save_tasks(self):
        """Save tasks to file"""
        try:
            with open(TASKS_FILE, 'w') as f:
                json.dump(self.tasks, f, indent=2)
        except IOError:
            pass

class SystemUtils:
    """System information and maintenance utilities"""
    
    @staticmethod
    def get_system_info(detailed: bool = False) -> Dict[str, Any]:
        """Get system information"""
        info = {
            'platform': platform.platform(),
            'system': platform.system(),
            'processor': platform.processor(),
            'architecture': platform.architecture()[0],
            'hostname': platform.node(),
            'python_version': platform.python_version()
        }
        
        if detailed:
            try:
                # Memory information
                memory = psutil.virtual_memory()
                info['memory'] = {
                    'total': SystemUtils._format_bytes(memory.total),
                    'available': SystemUtils._format_bytes(memory.available),
                    'used': SystemUtils._format_bytes(memory.used),
                    'percentage': memory.percent
                }
                
                # Disk information
                disk = psutil.disk_usage('/')
                info['disk'] = {
                    'total': SystemUtils._format_bytes(disk.total),
                    'used': SystemUtils._format_bytes(disk.used),
                    'free': SystemUtils._format_bytes(disk.free),
                    'percentage': (disk.used / disk.total) * 100
                }
                
                # CPU information
                info['cpu'] = {
                    'cores': psutil.cpu_count(),
                    'usage': psutil.cpu_percent(interval=1)
                }
                
            except ImportError:
                info['detailed_info'] = 'Install psutil for detailed system information'
        
        return info
    
    @staticmethod
    def cleanup_system(logs: bool = False, temp: bool = False, preview: bool = False) -> Dict[str, List[str]]:
        """Clean up system files"""
        operations = defaultdict(list)
        
        if temp:
            temp_dir = Path(tempfile.gettempdir())
            temp_files = list(temp_dir.glob("*"))
            
            for temp_file in temp_files:
                try:
                    if temp_file.is_file():
                        if not preview:
                            temp_file.unlink()
                        operations['temp_files'].append(str(temp_file))
                    elif temp_file.is_dir() and not any(temp_file.iterdir()):
                        if not preview:
                            temp_file.rmdir()
                        operations['temp_dirs'].append(str(temp_file))
                except (OSError, PermissionError):
                    operations['failed'].append(str(temp_file))
        
        if logs:
            # Look for common log file locations
            log_patterns = [
                "*.log", "*.log.*", "*.out", "*.err"
            ]
            
            search_dirs = [Path.home(), Path.cwd()]
            
            for search_dir in search_dirs:
                for pattern in log_patterns:
                    for log_file in search_dir.glob(pattern):
                        if log_file.is_file():
                            try:
                                if not preview:
                                    log_file.unlink()
                                operations['log_files'].append(str(log_file))
                            except (OSError, PermissionError):
                                operations['failed'].append(str(log_file))
        
        return dict(operations)
    
    @staticmethod
    def _format_bytes(bytes_value: int) -> str:
        """Format bytes in human-readable format"""
        for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
            if bytes_value < 1024:
                return f"{bytes_value:.1f} {unit}"
            bytes_value /= 1024
        return f"{bytes_value:.1f} PB"

def create_parser():
    """Create the argument parser"""
    parser = argparse.ArgumentParser(
        description='Multi-Purpose Command-Line Utility',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s files organize ./downloads --by-type
  %(prog)s files clean ./downloads --empty-dirs --duplicates --preview
  %(prog)s calc "sin(pi/2) + cos(0)"
  %(prog)s tasks add "Complete project" --priority high --due 2025-08-20
  %(prog)s tasks list --filter pending --sort priority
  %(prog)s system info --detailed
        """
    )
    
    subparsers = parser.add_subparsers(dest='command', help='Available commands')
    
    # Files subcommand
    files_parser = subparsers.add_parser('files', help='File management operations')
    files_subparsers = files_parser.add_subparsers(dest='files_action')
    
    # Files organize
    organize_parser = files_subparsers.add_parser('organize', help='Organize files')
    organize_parser.add_argument('directory', help='Directory to organize')
    organize_group = organize_parser.add_mutually_exclusive_group()
    organize_group.add_argument('--by-type', action='store_true', help='Organize by file type')
    organize_group.add_argument('--by-date', action='store_true', help='Organize by date')
    organize_group.add_argument('--by-size', action='store_true', help='Organize by size')
    organize_parser.add_argument('--preview', action='store_true', help='Preview changes without executing')
    
    # Files clean
    clean_parser = files_subparsers.add_parser('clean', help='Clean directory')
    clean_parser.add_argument('directory', help='Directory to clean')
    clean_parser.add_argument('--empty-dirs', action='store_true', help='Remove empty directories')
    clean_parser.add_argument('--duplicates', action='store_true', help='Remove duplicate files')
    clean_parser.add_argument('--preview', action='store_true', help='Preview changes without executing')
    
    # Files find
    find_parser = files_subparsers.add_parser('find', help='Find files')
    find_parser.add_argument('pattern', help='Search pattern (glob or regex)')
    find_parser.add_argument('directory', nargs='?', default='.', help='Directory to search')
    find_parser.add_argument('--type', help='File type filter')
    find_parser.add_argument('--min-size', type=int, help='Minimum file size in bytes')
    find_parser.add_argument('--max-size', type=int, help='Maximum file size in bytes')
    
    # Calculator subcommand
    calc_parser = subparsers.add_parser('calc', help='Calculator operations')
    calc_parser.add_argument('expression', nargs='?', help='Mathematical expression to evaluate')
    calc_parser.add_argument('--precision', type=int, default=10, help='Decimal precision')
    calc_parser.add_argument('--history', action='store_true', help='Show calculation history')
    calc_parser.add_argument('--clear-history', action='store_true', help='Clear calculation history')
    
    # Tasks subcommand
    tasks_parser = subparsers.add_parser('tasks', help='Task management')
    tasks_subparsers = tasks_parser.add_subparsers(dest='tasks_action')
    
    # Tasks add
    add_parser = tasks_subparsers.add_parser('add', help='Add new task')
    add_parser.add_argument('description', help='Task description')
    add_parser.add_argument('--priority', choices=['low', 'medium', 'high'], default='medium')
    add_parser.add_argument('--due', help='Due date (YYYY-MM-DD)')
    
    # Tasks list
    list_parser = tasks_subparsers.add_parser('list', help='List tasks')
    list_parser.add_argument('--filter', choices=['all', 'pending', 'completed', 'overdue'], 
                           default='all', help='Filter tasks')
    list_parser.add_argument('--sort', choices=['created', 'priority', 'due_date'], 
                           default='created', help='Sort tasks')
    list_parser.add_argument('--stats', action='store_true', help='Show task statistics')
    
    # Tasks complete
    complete_parser = tasks_subparsers.add_parser('complete', help='Complete task')
    complete_parser.add_argument('id', type=int, help='Task ID')
    
    # Tasks remove
    remove_parser = tasks_subparsers.add_parser('remove', help='Remove task')
    remove_parser.add_argument('id', type=int, help='Task ID')
    
    # System subcommand
    system_parser = subparsers.add_parser('system', help='System utilities')
    system_subparsers = system_parser.add_subparsers(dest='system_action')
    
    # System info
    info_parser = system_subparsers.add_parser('info', help='Show system information')
    info_parser.add_argument('--detailed', action='store_true', help='Show detailed information')
    
    # System cleanup
    cleanup_parser = system_subparsers.add_parser('cleanup', help='Clean up system')
    cleanup_parser.add_argument('--logs', action='store_true', help='Clean log files')
    cleanup_parser.add_argument('--temp', action='store_true', help='Clean temporary files')
    cleanup_parser.add_argument('--preview', action='store_true', help='Preview changes without executing')
    
    return parser

def format_output(data: Any, title: str = None) -> str:
    """Format output with colors and styling"""
    output = []
    
    if title:
        output.append(f"{Colors.BOLD}{Colors.CYAN}=== {title} ==={Colors.END}")
        output.append("")
    
    if isinstance(data, dict):
        for key, value in data.items():
            if isinstance(value, list):
                output.append(f"{Colors.YELLOW}{key}:{Colors.END}")
                for item in value:
                    output.append(f"  • {item}")
            else:
                output.append(f"{Colors.YELLOW}{key}:{Colors.END} {value}")
    elif isinstance(data, list):
        for item in data:
            if isinstance(item, dict):
                output.append(format_dict_item(item))
            else:
                output.append(f"• {item}")
    else:
        output.append(str(data))
    
    return "\n".join(output)

def format_dict_item(item: Dict[str, Any]) -> str:
    """Format dictionary item for display"""
    lines = []
    for key, value in item.items():
        if key == 'id':
            lines.append(f"{Colors.CYAN}[{value}]{Colors.END}")
        elif key == 'priority':
            color = Colors.RED if value == 'high' else Colors.YELLOW if value == 'medium' else Colors.GREEN
            lines.append(f"{color}{value.upper()}{Colors.END}")
        elif key == 'completed':
            status = f"{Colors.GREEN}✓{Colors.END}" if value else f"{Colors.RED}✗{Colors.END}"
            lines.append(f"Status: {status}")
        else:
            lines.append(f"{key}: {value}")
    return " | ".join(lines)

def main():
    """Main entry point"""
    # Disable colors if not in terminal
    if not sys.stdout.isatty():
        Colors.disable()
    
    parser = create_parser()
    args = parser.parse_args()
    
    try:
        if args.command == 'files':
            organizer = FileOrganizer()
            
            if args.files_action == 'organize':
                if args.by_date:
                    result = organizer.organize_by_date(args.directory, args.preview)
                    title = "Files Organized by Date" + (" (Preview)" if args.preview else "")
                elif args.by_size:
                    result = organizer.organize_by_size(args.directory, args.preview)
                    title = "Files Organized by Size" + (" (Preview)" if args.preview else "")
                else:  # default to by-type
                    result = organizer.organize_by_type(args.directory, args.preview)
                    title = "Files Organized by Type" + (" (Preview)" if args.preview else "")
                
                print(format_output(result, title))
            
            elif args.files_action == 'clean':
                result = organizer.clean_directory(
                    args.directory, args.empty_dirs, args.duplicates, args.preview
                )
                title = "Directory Cleanup" + (" (Preview)" if args.preview else "")
                print(format_output(result, title))
            
            elif args.files_action == 'find':
                result = organizer.find_files(
                    args.pattern, args.directory, args.type, args.min_size, args.max_size
                )
                print(format_output(result, f"Found {len(result)} files"))
        
        elif args.command == 'calc':
            calculator = Calculator()
            
            if args.clear_history:
                calculator.clear_history()
                print(f"{Colors.GREEN}Calculation history cleared.{Colors.END}")
                return
            
            if args.history:
                history = calculator.get_history()
                print(format_output(history, "Calculation History"))
                return
            
            if not args.expression:
                print(f"{Colors.RED}Error: No expression provided{Colors.END}")
                return
            
            result = calculator.evaluate(args.expression, args.precision)
            if result['success']:
                print(f"{Colors.GREEN}{result['expression']} = {result['result']}{Colors.END}")
            else:
                print(f"{Colors.RED}Error: {result['error']}{Colors.END}")
        
        elif args.command == 'tasks':
            task_manager = TaskManager()
            
            if args.tasks_action == 'add':
                task = task_manager.add_task(args.description, args.priority, args.due)
                print(f"{Colors.GREEN}Task added: [{task['id']}] {task['description']}{Colors.END}")
            
            elif args.tasks_action == 'list':
                tasks = task_manager.list_tasks(args.filter, args.sort)
                print(format_output(tasks, f"Tasks ({args.filter})"))
                
                if args.stats:
                    stats = task_manager.get_statistics()
                    print("\n" + format_output(stats, "Task Statistics"))
            
            elif args.tasks_action == 'complete':
                if task_manager.complete_task(args.id):
                    print(f"{Colors.GREEN}Task {args.id} marked as completed.{Colors.END}")
                else:
                    print(f"{Colors.RED}Task {args.id} not found.{Colors.END}")
            
            elif args.tasks_action == 'remove':
                if task_manager.remove_task(args.id):
                    print(f"{Colors.GREEN}Task {args.id} removed.{Colors.END}")
                else:
                    print(f"{Colors.RED}Task {args.id} not found.{Colors.END}")
        
        elif args.command == 'system':
            if args.system_action == 'info':
                info = SystemUtils.get_system_info(args.detailed)
                print(format_output(info, "System Information"))
            
            elif args.system_action == 'cleanup':
                result = SystemUtils.cleanup_system(args.logs, args.temp, args.preview)
                title = "System Cleanup" + (" (Preview)" if args.preview else "")
                print(format_output(result, title))
        
        else:
            parser.print_help()
    
    except KeyboardInterrupt:
        print(f"\n{Colors.YELLOW}Operation cancelled by user.{Colors.END}")
        sys.exit(1)
    except Exception as e:
        print(f"{Colors.RED}Error: {str(e)}{Colors.END}")
        sys.exit(1)

if __name__ == '__main__':
    main()
