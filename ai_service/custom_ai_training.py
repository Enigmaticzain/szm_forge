"""
SZM Forge - Custom AI Training Service
========================================

This module records screen/action observations only. The base custom-model
interface fails closed: no validated inference, pattern-learning, or training
provider is configured, so it does not invent predictions or metrics.

Usage:
    python custom_ai_training.py --train --data_dir ./training_data
    python custom_ai_training.py --serve --model ./my_model
    python custom_ai_training.py --capture --duration 300
"""

import os
import sys
import json
import argparse
import time
import threading
from pathlib import Path
from dataclasses import dataclass, asdict
from typing import List, Dict, Optional, Tuple
from datetime import datetime


CUSTOM_AI_UNAVAILABLE_DETAIL = (
    "Custom AI inference and training are unavailable: no validated model "
    "runtime is configured."
)


class CustomAIUnavailableError(RuntimeError):
    """Raised when a caller requests an unavailable custom-AI operation."""


# Optional imports with fallbacks
try:
    import cv2
    OPENCV_AVAILABLE = True
except ImportError:
    OPENCV_AVAILABLE = False
    print("Warning: OpenCV not available. Vision features disabled.")

try:
    import numpy as np
    NUMPY_AVAILABLE = True
except ImportError:
    NUMPY_AVAILABLE = False
    print("Warning: NumPy not available.")

try:
    from PIL import Image
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False
    print("Warning: PIL not available.")


# =============================================================================
# DATA STRUCTURES
# =============================================================================

@dataclass
class ScreenCapture:
    """Represents a captured screen frame."""
    id: str
    timestamp: int
    image_path: str
    width: int
    height: int
    window_title: str
    detected_elements: List[Dict]
    context: Dict


@dataclass
class UserAction:
    """Represents a user action."""
    id: str
    action_type: str
    timestamp: int
    x: int
    y: int
    duration_ms: int
    element_id: str
    element_type: str
    element_text: str
    context: Dict
    screenshot_before: str
    screenshot_after: str
    outcome: str
    success: bool


@dataclass
class LearningPattern:
    """Represents a learned action pattern."""
    id: str
    pattern_type: str
    description: str
    actions: List[str]
    trigger_context: str
    success_rate: Optional[float] = None
    confidence: Optional[float] = None
    times_demonstrated: int = 0


@dataclass
class TrainingData:
    """Training data container."""
    captures: List[ScreenCapture]
    actions: List[UserAction]
    patterns: List[LearningPattern]
    metadata: Dict


# =============================================================================
# CUSTOM AI MODEL INTERFACE
# =============================================================================

class CustomAIModel:
    """
    Interface for your custom-trained AI model.
    
    Override these methods to integrate your own model:
    - load_model(): Load your trained model weights
    - preprocess_input(): Convert screen capture to model input
    - predict(): Run inference on screen capture
    - train(): Fine-tune on new training data
    """
    
    def __init__(self, model_path: str, config: Optional[Dict] = None):
        self.model_path = model_path
        self.config = config or {}
        self.model = None
        self.is_loaded = False
        
    def load_model(self) -> bool:
        """
        Load your trained model from disk.
        Returns True if successful, False otherwise.
        """
        self.is_loaded = False
        self.model = None
        print(CUSTOM_AI_UNAVAILABLE_DETAIL)
        return False
        
    def preprocess_input(self, image_data, actions: List[Dict]) -> any:
        """
        Preprocess screen capture and actions into model input format.
        
        Args:
            image_data: Raw image bytes or numpy array
            actions: List of recent user actions
            
        Returns:
            Preprocessed input ready for model inference
        """
        if not OPENCV_AVAILABLE or not NUMPY_AVAILABLE:
            return None
            
        # Convert to numpy array if needed
        if isinstance(image_data, bytes):
            nparr = np.frombuffer(image_data, np.uint8)
            img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        else:
            img = image_data
            
        # Resize to standard input size
        img = cv2.resize(img, (224, 224))
        
        # Normalize pixel values
        img = img.astype(np.float32) / 255.0
        
        # Add batch dimension
        img = np.expand_dims(img, axis=0)
        
        return img
        
    def predict(self, screen_capture: ScreenCapture, 
                context: Dict) -> Dict:
        """
        Run inference to predict next action or analyze screen.
        
        Args:
            screen_capture: Current screen capture
            context: Additional context (recent actions, goals, etc.)
            
        Returns:
            Dictionary with predictions:
            - suggested_action: Predicted next action
            - confidence: Model confidence (0-1)
            - reasoning: Explanation of the prediction
            - detected_intents: Recognized user intentions
        """
        return {
            "status": "unavailable",
            "suggested_action": None,
            "confidence": None,
            "confidence_status": "unavailable — no validated custom model inference",
            "reasoning": CUSTOM_AI_UNAVAILABLE_DETAIL,
            "detected_intents": [],
            "error": CUSTOM_AI_UNAVAILABLE_DETAIL,
        }
        
    def train(self, training_batch: List[Tuple[ScreenCapture, UserAction]], 
              epochs: int = 10, learning_rate: float = 0.001) -> Dict:
        """
        Fine-tune the model on new training data.
        
        Args:
            training_batch: List of (screen_capture, action) pairs
            epochs: Number of training epochs
            learning_rate: Learning rate for optimization
            
        Returns:
            Training metrics dictionary
        """
        return {
            "status": "unavailable",
            "error": CUSTOM_AI_UNAVAILABLE_DETAIL,
            "confidence": None,
        }
        
    def save_model(self, output_path: str) -> bool:
        """
        Save the trained model to disk.
        """
        print(CUSTOM_AI_UNAVAILABLE_DETAIL)
        return False
        
    def export_for_inference(self, output_path: str, format: str = "onnx") -> bool:
        """
        Export model in inference-optimized format.
        """
        print(CUSTOM_AI_UNAVAILABLE_DETAIL)
        return False


# =============================================================================
# SCREEN CAPTURE SERVICE
# =============================================================================

class ScreenCaptureService:
    """
    Captures screen content for AI analysis.
    
    Platform-specific implementations:
    - Windows: MSS or Pillow + win32api
    - Linux: Scrot or X11
    - macOS: pyautogui or screencapture
    """
    
    def __init__(self, config: Optional[Dict] = None):
        self.config = config or {}
        self.is_running = False
        self.capture_thread = None
        self.frames = []
        self.frame_callback = None
        
    def capture_screen(self) -> Optional[bytes]:
        """Capture the current screen."""
        if not OPENCV_AVAILABLE:
            return None
            
        try:
            # Windows: Capture desktop
            if sys.platform == 'win32':
                import mss
                with mss.mss() as sct:
                    monitor = sct.monitors[1]
                    screenshot = sct.grab(monitor)
                    return cv2.cvtColor(
                        np.array(screenshot), 
                        cv2.COLOR_RGBA2RGB
                    )
                    
            # Linux: X11 capture
            elif sys.platform == 'linux':
                # Use xlib or scrot
                return None
                
            # macOS: screencapture
            elif sys.platform == 'darwin':
                import subprocess
                subprocess.run(['screencapture', '-x', '/tmp/screen.png'])
                return cv2.imread('/tmp/screen.png')
                
        except Exception as e:
            print(f"Capture error: {e}")
            
        return None
        
    def detect_ui_elements(self, image) -> List[Dict]:
        """Detect UI elements in the captured screen."""
        if not OPENCV_AVAILABLE or image is None:
            return []
            
        elements = []
        
        try:
            # Convert to grayscale
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
            
            # Edge detection
            edges = cv2.Canny(gray, 50, 150)
            
            # Find contours
            contours, _ = cv2.findContours(
                edges, 
                cv2.RETR_EXTERNAL, 
                cv2.CHAIN_APPROX_SIMPLE
            )
            
            # Filter and classify elements
            for contour in contours:
                area = cv2.contourArea(contour)
                
                # Filter by size (likely buttons, etc.)
                if 500 < area < 50000:
                    x, y, w, h = cv2.boundingRect(contour)
                    aspect_ratio = w / h
                    
                    # Classify element type
                    if 0.5 < aspect_ratio < 10:
                        if h < 30:  # Likely a button
                            elements.append({
                                "type": "button",
                                "bounds": {"x": int(x), "y": int(y), 
                                          "width": int(w), "height": int(h)},
                                "center": {"x": int(x + w/2), "y": int(y + h/2)}
                            })
                        elif aspect_ratio > 2:  # Likely a text field
                            elements.append({
                                "type": "text_field",
                                "bounds": {"x": int(x), "y": int(y),
                                          "width": int(w), "height": int(h)},
                                "center": {"x": int(x + w/2), "y": int(y + h/2)}
                            })
                            
        except Exception as e:
            print(f"Element detection error: {e}")
            
        return elements
        
    def start_capture_loop(self, duration_seconds: int, 
                          callback=None) -> List[ScreenCapture]:
        """
        Continuously capture screens for the specified duration.
        
        Args:
            duration_seconds: How long to capture
            callback: Optional callback for each frame
            
        Returns:
            List of captured screens
        """
        self.is_running = True
        self.frames = []
        self.frame_callback = callback
        
        fps = self.config.get("capture_fps", 5)
        interval = 1.0 / fps
        start_time = time.time()
        
        print(f"Starting capture loop at {fps} FPS for {duration_seconds}s...")
        
        while self.is_running and (time.time() - start_time) < duration_seconds:
            capture_start = time.time()
            
            # Capture screen
            frame = self.capture_screen()
            if frame is not None:
                # Detect elements
                elements = self.detect_ui_elements(frame)
                
                # Create capture object
                capture = ScreenCapture(
                    id=f"capture_{int(time.time() * 1000)}",
                    timestamp=int(time.time() * 1000),
                    image_path="",  # Would save to disk
                    width=frame.shape[1],
                    height=frame.shape[0],
                    window_title="",  # Would get from OS
                    detected_elements=elements,
                    context={}
                )
                
                self.frames.append(capture)
                
                # Call callback if provided
                if callback:
                    callback(capture)
                    
            # Maintain frame rate
            elapsed = time.time() - capture_start
            if elapsed < interval:
                time.sleep(interval - elapsed)
                
        print(f"Capture complete. Captured {len(self.frames)} frames.")
        return self.frames
        
    def stop_capture_loop(self):
        """Stop the continuous capture loop."""
        self.is_running = False


# =============================================================================
# ACTION CAPTURE SERVICE  
# =============================================================================

class ActionCaptureService:
    """
    Captures and records user actions for pattern learning.
    
    Integrates with your application's event system to record:
    - Mouse clicks, drags, scrolls
    - Keyboard inputs
    - UI element interactions
    """
    
    def __init__(self, config: Optional[Dict] = None):
        self.config = config or {}
        self.is_recording = False
        self.actions = []
        self.action_callback = None
        self.current_session_id = None
        
    def start_recording(self, session_id: str = None) -> str:
        """Start recording user actions."""
        if session_id is None:
            session_id = f"session_{int(time.time() * 1000)}"
            
        self.current_session_id = session_id
        self.actions = []
        self.is_recording = True
        
        print(f"Started recording actions for session: {session_id}")
        return session_id
        
    def stop_recording(self) -> List[UserAction]:
        """Stop recording and return captured actions."""
        self.is_recording = False
        print(f"Stopped recording. Captured {len(self.actions)} actions.")
        return self.actions
        
    def record_action(self, action: UserAction):
        """Record a single user action."""
        if not self.is_recording:
            return
            
        self.actions.append(action)
        
        if self.action_callback:
            self.action_callback(action)
            
    def record_mouse_click(self, x: int, y: int, button: int = 1,
                          element_id: str = "", element_type: str = "",
                          element_text: str = "", context: Dict = None):
        """Record a mouse click action."""
        action = UserAction(
            id=f"action_{int(time.time() * 1000)}",
            action_type="mouse_click",
            timestamp=int(time.time() * 1000),
            x=x,
            y=y,
            duration_ms=0,
            element_id=element_id,
            element_type=element_type,
            element_text=element_text,
            context=context or {},
            screenshot_before="",
            screenshot_after="",
            outcome="success",
            success=True
        )
        self.record_action(action)
        
    def record_keyboard_input(self, text: str, context: Dict = None):
        """Record keyboard input."""
        action = UserAction(
            id=f"action_{int(time.time() * 1000)}",
            action_type="keyboard_input",
            timestamp=int(time.time() * 1000),
            x=0,
            y=0,
            duration_ms=0,
            element_id="",
            element_type="text_field",
            element_text=text[:100],  # Truncate long text
            context=context or {},
            screenshot_before="",
            screenshot_after="",
            outcome="success",
            success=True
        )
        self.record_action(action)
        
    def detect_action_patterns(self) -> List[LearningPattern]:
        """Refuse to turn recorded actions into unvalidated learned patterns."""
        raise CustomAIUnavailableError(CUSTOM_AI_UNAVAILABLE_DETAIL)


# =============================================================================
# TRAINING PIPELINE
# =============================================================================

class TrainingPipeline:
    """
    Manages the complete training pipeline for the custom AI.
    
    Handles:
    - Data collection and preprocessing
    - Training loop with validation
    - Model checkpointing
    - Metrics tracking
    """
    
    def __init__(self, model: CustomAIModel, config: Optional[Dict] = None):
        self.model = model
        self.config = config or {}
        self.training_data = TrainingData(
            captures=[],
            actions=[],
            patterns=[],
            metadata={}
        )
        self.checkpoints_dir = Path("./checkpoints")
        self.data_dir = Path("./training_data")
        
    def collect_training_data(self, duration_seconds: int = 60):
        """Collect training data through screen and action capture."""
        print(f"Collecting training data for {duration_seconds} seconds...")
        
        # Start capture services
        screen_service = ScreenCaptureService(self.config)
        action_service = ActionCaptureService(self.config)
        
        session_id = action_service.start_recording()
        captures = screen_service.start_capture_loop(duration_seconds)
        action_service.stop_recording()
        
        # Combine data
        self.training_data.captures = captures
        self.training_data.actions = action_service.actions
        
        print(f"Collected {len(captures)} captures and {len(action_service.actions)} actions")
        
    def prepare_batch(self, batch_size: int = 32) -> List[Tuple]:
        """Prepare a training batch from collected data."""
        batch = []
        
        # Match captures with subsequent actions
        for i, capture in enumerate(self.training_data.captures[:-1]):
            # Find action that happened after this capture
            capture_time = capture.timestamp
            next_capture_time = self.training_data.captures[i + 1].timestamp
            
            for action in self.training_data.actions:
                if capture_time <= action.timestamp < next_capture_time:
                    batch.append((capture, action))
                    break
                    
            if len(batch) >= batch_size:
                break
                
        return batch
        
    def train(self, epochs: int = 10, batch_size: int = 32,
              validation_split: float = 0.2) -> Dict:
        """Run the training loop."""
        if not self.model.is_loaded:
            print("Loading model...")
            if not self.model.load_model():
                return {"status": "unavailable", "error": CUSTOM_AI_UNAVAILABLE_DETAIL}
                
        print(f"Starting training for {epochs} epochs...")
        
        metrics_history = {
            "train_loss": [],
            "train_accuracy": [],
            "val_loss": [],
            "val_accuracy": []
        }
        
        for epoch in range(epochs):
            # Prepare batch
            batch = self.prepare_batch(batch_size)
            
            if not batch:
                print("No training data available")
                break
                
            # Train
            print(f"Epoch {epoch + 1}/{epochs} - Training on {len(batch)} samples...")
            metrics = self.model.train(batch, epochs=1)
            if metrics.get("status") == "unavailable":
                return metrics

            loss = metrics.get("average_loss")
            accuracy = metrics.get("accuracy")
            if not isinstance(loss, (int, float)) or not isinstance(accuracy, (int, float)):
                return {
                    "status": "unavailable",
                    "error": "The custom model returned no measured training metrics.",
                }

            # Track only metrics actually returned by the model.
            metrics_history["train_loss"].append(loss)
            metrics_history["train_accuracy"].append(accuracy)
            print(f"  Loss: {loss}, Accuracy: {accuracy}")

        if not metrics_history["train_loss"]:
            return {
                "status": "unavailable",
                "error": "No measured training result is available.",
            }
        return metrics_history
        
    def save_checkpoint(self, name: str = "latest"):
        """Save a model checkpoint."""
        checkpoint_path = self.checkpoints_dir / f"model_{name}.pt"
        if not self.model.save_model(str(checkpoint_path)):
            raise CustomAIUnavailableError(CUSTOM_AI_UNAVAILABLE_DETAIL)
        
    def export_inference_model(self, format: str = "onnx"):
        """Export model for inference."""
        export_path = self.checkpoints_dir / f"model_inference.{format}"
        if not self.model.export_for_inference(str(export_path), format):
            raise CustomAIUnavailableError(CUSTOM_AI_UNAVAILABLE_DETAIL)


# =============================================================================
# MAIN ENTRY POINT
# =============================================================================

def main():
    parser = argparse.ArgumentParser(description="SZM Forge AI Training Service")
    parser.add_argument("--mode", choices=["train", "capture", "serve"],
                       default="train", help="Operation mode")
    parser.add_argument("--model", default="./model.pt",
                       help="Path to model file")
    parser.add_argument("--data_dir", default="./training_data",
                       help="Training data directory")
    parser.add_argument("--duration", type=int, default=60,
                       help="Capture duration in seconds")
    parser.add_argument("--epochs", type=int, default=10,
                       help="Number of training epochs")
    parser.add_argument("--batch_size", type=int, default=32,
                       help="Training batch size")
    
    args = parser.parse_args()
    
    # Initialize model
    model = CustomAIModel(args.model)
    
    if args.mode == "capture":
        # Capture training data
        screen_service = ScreenCaptureService()
        action_service = ActionCaptureService()
        
        print(f"Starting capture for {args.duration} seconds...")
        print("Press Ctrl+C to stop early")
        
        try:
            session_id = action_service.start_recording()
            captures = screen_service.start_capture_loop(args.duration)
            
            # Save collected data
            training_data = TrainingData(
                captures=captures,
                actions=action_service.actions,
                # Recording is available; learned-pattern detection is not.
                patterns=[],
                metadata={
                    "session_id": session_id,
                    "duration": args.duration,
                    "timestamp": datetime.now().isoformat(),
                    "pattern_learning": "unavailable — no validated pattern provider",
                }
            )
            
            # Save to file
            os.makedirs(args.data_dir, exist_ok=True)
            with open(f"{args.data_dir}/training_data.json", "w") as f:
                # Convert to JSON-serializable format
                json.dump({
                    "captures": [asdict(c) for c in training_data.captures],
                    "actions": [asdict(a) for a in training_data.actions],
                    "patterns": [asdict(p) for p in training_data.patterns],
                    "metadata": training_data.metadata
                }, f, indent=2)
                
            print(f"Training data saved to {args.data_dir}/training_data.json")
            
        except KeyboardInterrupt:
            print("\nCapture interrupted by user")
            
        finally:
            screen_service.stop_capture_loop()
            action_service.stop_recording()
            
    elif args.mode == "train":
        # Train the model
        pipeline = TrainingPipeline(model)
        
        # Load existing training data if available
        data_file = Path(args.data_dir) / "training_data.json"
        if data_file.exists():
            print(f"Loading existing training data from {data_file}")
            with open(data_file) as f:
                data = json.load(f)
                pipeline.training_data.captures = [
                    ScreenCapture(**c) for c in data.get("captures", [])
                ]
                pipeline.training_data.actions = [
                    UserAction(**a) for a in data.get("actions", [])
                ]
                pipeline.training_data.patterns = [
                    LearningPattern(**p) for p in data.get("patterns", [])
                ]
                pipeline.training_data.metadata = data.get("metadata", {})
        
        # Run training
        metrics = pipeline.train(
            epochs=args.epochs,
            batch_size=args.batch_size
        )
        
        if metrics.get("status") == "unavailable":
            print(metrics.get("error", CUSTOM_AI_UNAVAILABLE_DETAIL))
            return 1

        # Save checkpoint
        pipeline.save_checkpoint("latest")
        
        # Export for inference
        pipeline.export_inference_model("onnx")
        
        print("\nTraining complete!")
        print(f"Final metrics: {metrics}")
        
    elif args.mode == "serve":
        # Start inference server
        print(f"Loading model from {args.model}...")
        
        if not model.load_model():
            print("Failed to load model. Please train a model first.")
            return 1
            
        print("Model loaded. Starting inference server...")
        print("Press Ctrl+C to stop")
        
        # Placeholder for HTTP/gRPC server
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            print("\nServer stopped")
            
    return 0


if __name__ == "__main__":
    sys.exit(main())
