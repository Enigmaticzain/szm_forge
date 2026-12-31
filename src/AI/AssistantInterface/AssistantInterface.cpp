#include "AssistantInterface.hpp"
#include <algorithm>
#include <iostream>
#include <sstream>
#include <iomanip>

namespace SZM::AI::UI {
namespace {
constexpr const char* kAssistantUnavailable =
    "Remote AI is unavailable: no validated reasoning provider is configured.";
}

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// ASSISTANT INTERFACE
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

AssistantInterface& AssistantInterface::GetInstance() {
    static AssistantInterface instance;
    return instance;
}

AssistantInterface::AssistantInterface() = default;

AssistantInterface::~AssistantInterface() {
    Shutdown();
}

void AssistantInterface::Initialize() {
    m_Learning.Initialize();
    m_CurrentSuggestions.clear();
    m_State = AssistantState{};
    m_State.current_screen = "Unavailable";
    m_State.current_app = "Unavailable";
    m_State.confidence = std::nullopt;
    AddMessage(MessageRole::SYSTEM, kAssistantUnavailable);
}

void AssistantInterface::Shutdown() {
    m_Learning.Shutdown();
    std::cout << "[AssistantInterface] Shutdown complete" << std::endl;
}

void AssistantInterface::Update() {
    // Update learning system
    m_Learning.Update();
    
    // Update local state
    UpdateState();
    
    // Process suggestions
    ProcessSuggestions();
}

void AssistantInterface::UpdateState() {
    m_State.is_active = m_Learning.IsActive();
    m_State.is_listening = false;
    m_State.is_thinking = false;
    m_State.learning_mode = m_Learning.GetLearningMode();
    m_State.patterns_learned = m_Learning.GetTotalLearnedPatterns();
    m_State.confidence = m_Learning.GetOverallConfidence();
    m_State.actions_observed = 0;
    m_State.current_screen = "Unavailable";
    m_State.current_app = "Unavailable";
    m_State.detected_elements.clear();
}

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// RENDERING
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

void AssistantInterface::Render() {
    if (!m_ShowInterface) return;
    
    RenderMainPanel();
}

void AssistantInterface::RenderMainPanel() {
    ImGui::SetNextWindowSize(ImVec2(400, 600), ImGuiCond_FirstUseEver);
    
    if (!ImGui::Begin("AI Assistant", &m_ShowInterface, 
                      ImGuiWindowFlags_NoScrollbar | 
                      ImGuiWindowFlags_NoScrollWithMouse)) {
        ImGui::End();
        return;
    }
    
    RenderContent();
    
    ImGui::End();
}

void AssistantInterface::RenderContent() {
    // Header with status
    RenderHeader();
    ImGui::Separator();
    
    // Learning mode selector
    RenderLearningModeSelector();
    ImGui::Spacing();
    
    // Quick actions
    RenderQuickActions();
    ImGui::Spacing();
    
    // Conversation history
    if (m_ShowConversation) {
        RenderConversationHistory();
    }
    
    // Suggestions bar
    RenderSuggestionBar();
    
    // Stats (collapsible)
    if (ImGui::CollapsingHeader("Statistics", ImGuiTreeNodeFlags_DefaultOpen)) {
        RenderStats();
    }
    
    // Settings
    if (m_ShowSettings) {
        RenderSettings();
    }
}

void AssistantInterface::RenderHeader() {
    ImGui::TextColored(ImVec4(0.8f, 0.8f, 0.8f, 1.0f), "Status: UNAVAILABLE");
    ImGui::SameLine(ImGui::GetWindowWidth() - 80);
    if (ImGui::Button(m_ShowSettings ? "Hide Settings" : "Settings")) {
        m_ShowSettings = !m_ShowSettings;
    }
}

void AssistantInterface::RenderLearningModeSelector() {
    ImGui::TextWrapped("AI learning modes are unavailable; no actions will be observed or suggested.");
}

void AssistantInterface::RenderQuickActions() {
    ImGui::TextWrapped("Screen capture, context analysis, and AI actions are unavailable.");
}

void AssistantInterface::RenderConversationHistory() {
    if (ImGui::CollapsingHeader("Conversation", ImGuiTreeNodeFlags_DefaultOpen)) {
        
        // Toggle button
        ImGui::SameLine(ImGui::GetWindowWidth() - 100);
        if (ImGui::Button(m_ShowConversation ? "Hide" : "Show")) {
            m_ShowConversation = !m_ShowConversation;
        }
        
        ImGui::BeginChild("ConversationArea", ImVec2(0, 200), true);
        
        for (const auto& msg : m_ConversationHistory) {
            RenderMessage(msg);
        }
        
        ImGui::EndChild();
        
        // Input field
        ImGui::Separator();
        ImGui::InputTextMultiline("##Input", m_InputBuffer, sizeof(m_InputBuffer),
                                   ImVec2(-80, 60));
        
        ImGui::SameLine();
        if (ImGui::Button("Send", ImVec2(70, 0))) {
            if (strlen(m_InputBuffer) > 0) {
                SendMessage(m_InputBuffer);
                memset(m_InputBuffer, 0, sizeof(m_InputBuffer));
            }
        }
    }
}

void AssistantInterface::RenderMessage(const ConversationMessage& message) {
    ImVec4 color;
    const char* prefix;
    
    switch (message.role) {
        case MessageRole::USER:
            color = m_UserColor;
            prefix = "You: ";
            break;
        case MessageRole::ASSISTANT:
            color = m_AssistantColor;
            prefix = "AI: ";
            break;
        case MessageRole::SYSTEM:
            color = m_SystemColor;
            prefix = "[System] ";
            break;
    }
    
    ImGui::PushStyleColor(ImGuiCol_Text, color);
    
    ImGui::Text(prefix);
    ImGui::SameLine();
    ImGui::TextWrapped(message.content.c_str());
    
    ImGui::PopStyleColor();
    
    // If it's a suggestion, show accept/reject buttons
    if (!message.action_id.empty() && message.role == MessageRole::ASSISTANT) {
        ImGui::Indent();
        if (ImGui::Button(("Accept##" + message.id).c_str())) {
            AcceptSuggestion(message.action_id);
        }
        ImGui::SameLine();
        if (ImGui::Button(("Dismiss##" + message.id).c_str())) {
            RejectSuggestion(message.action_id);
        }
        ImGui::Unindent();
    }
    
    ImGui::Spacing();
}

void AssistantInterface::RenderSuggestionBar() {
    if (m_CurrentSuggestions.empty()) return;
    
    ImGui::Separator();
    ImGui::Text("Suggestions:");
    ImGui::BeginGroup();
    
    for (const auto& suggestion : m_CurrentSuggestions) {
        RenderSuggestion(suggestion);
    }
    
    ImGui::EndGroup();
}

void AssistantInterface::RenderSuggestion(const Learning::AssistantResponse& suggestion) {
    ImGui::TextWrapped("%s", suggestion.message.c_str());
    ImGui::TextUnformatted("AI suggestion unavailable; no action can be applied.");
}

void AssistantInterface::RenderStats() {
    ImGui::Columns(2);
    
    // Left column
    ImGui::Text("Patterns Learned:");
    ImGui::TextColored(ImVec4(0.3f, 0.6f, 1.0f, 1.0f), 
                       "%d", m_State.patterns_learned);
    
    ImGui::NextColumn();
    
    // Right column
    ImGui::Text("Actions Observed:");
    ImGui::TextColored(ImVec4(0.3f, 0.6f, 1.0f, 1.0f), 
                       "%d", m_State.actions_observed);
    
    ImGui::NextColumn();
    
    ImGui::Text("Overall Confidence:");
    if (m_State.confidence) {
        ImGui::TextColored(ImVec4(0.3f, 0.6f, 1.0f, 1.0f),
                           "%.1f%%", *m_State.confidence * 100);
    } else {
        ImGui::TextUnformatted("Unavailable");
    }
    
    ImGui::NextColumn();
    
    ImGui::Text("Current Screen:");
    ImGui::TextWrapped(m_State.current_screen.c_str());
    
    ImGui::Columns(1);
}

void AssistantInterface::RenderSettings() {
    ImGui::Separator();
    ImGui::TextWrapped("AI learning settings are unavailable.");
    if (ImGui::Button("Clear Conversation")) {
        m_ConversationHistory.clear();
        AddMessage(MessageRole::SYSTEM, "Conversation cleared.");
    }
    ImGui::SameLine();
    if (ImGui::Button("Save State")) {
        m_Learning.AutoSave();
        AddMessage(MessageRole::SYSTEM, "State saved.");
    }
}

void AssistantInterface::RenderScreenPreview() {
    ImGui::TextWrapped("Screen capture and AI vision analysis are unavailable.");
}

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// INTERACTION
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

void AssistantInterface::SendMessage(const std::string& message) {
    if (message.empty()) return;
    AddMessage(MessageRole::USER, message);
    if (m_OnMessageSent) m_OnMessageSent(message);
    AddMessage(MessageRole::SYSTEM, kAssistantUnavailable);
}

void AssistantInterface::AcceptSuggestion(const std::string& suggestion_id) {
    m_CurrentSuggestions.erase(
        std::remove_if(m_CurrentSuggestions.begin(), m_CurrentSuggestions.end(),
            [&suggestion_id](const Learning::AssistantResponse& s) {
                return s.id == suggestion_id;
            }),
        m_CurrentSuggestions.end()
    );
    AddMessage(MessageRole::SYSTEM, "AI suggestions are unavailable; no action was applied.");
}

void AssistantInterface::RejectSuggestion(const std::string& suggestion_id) {
    // Remove from current suggestions
    m_CurrentSuggestions.erase(
        std::remove_if(m_CurrentSuggestions.begin(), m_CurrentSuggestions.end(),
            [&suggestion_id](const Learning::AssistantResponse& s) { 
                return s.id == suggestion_id; 
            }),
        m_CurrentSuggestions.end()
    );
    
    AddMessage(MessageRole::SYSTEM, "Suggestion dismissed.");
}

void AssistantInterface::StartTeachingMode() {
    AddMessage(MessageRole::SYSTEM, "AI teaching is unavailable; no demonstration was learned.");
}

void AssistantInterface::StopTeachingMode() {
    AddMessage(MessageRole::SYSTEM, "AI teaching is unavailable.");
}

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// HELPERS
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

void AssistantInterface::ProcessSuggestions() {
    // No validated suggestion provider is configured; never display fabricated actions.
    m_CurrentSuggestions.clear();
}

void AssistantInterface::AddMessage(MessageRole role, const std::string& content) {
    ConversationMessage msg;
    msg.id = "msg_" + std::to_string(m_ConversationHistory.size());
    msg.role = role;
    msg.content = content;
    msg.timestamp = std::chrono::system_clock::now().time_since_epoch().count();
    
    m_ConversationHistory.push_back(msg);
    
    // Keep history manageable
    while (m_ConversationHistory.size() > 100) {
        m_ConversationHistory.erase(m_ConversationHistory.begin());
    }
}

void AssistantInterface::SetOnSuggestionAccepted(
    std::function<void(const std::string&)> callback) {
    m_OnSuggestionAccepted = callback;
}

void AssistantInterface::SetOnMessageSent(
    std::function<void(const std::string&)> callback) {
    m_OnMessageSent = callback;
}

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// ASSISTANT PANEL
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

AssistantPanel::AssistantPanel() = default;

AssistantPanel::~AssistantPanel() {
    Shutdown();
}

void AssistantPanel::Initialize() {
    m_Interface.Initialize();
}

void AssistantPanel::Shutdown() {
    m_Interface.Shutdown();
}

void AssistantPanel::Render() {
    if (!m_AlwaysVisible && !m_Interface.IsVisible()) return;
    
    if (m_IsExpanded) {
        RenderExpanded();
    } else {
        RenderMinimized();
    }
}

void AssistantPanel::RenderExpanded() {
    // Animated transition
    if (m_ExpandAnim < 1.0f) {
        m_ExpandAnim = std::min(1.0f, m_ExpandAnim + ImGui::GetIO().DeltaTime * 5.0f);
    }
    
    ImGui::SetNextWindowPos(m_Position);
    ImGui::SetNextWindowSize(ImVec2(m_Size.x, m_Size.y * m_ExpandAnim));
    
    ImGui::Begin("AI Assistant Panel##Expanded", nullptr,
                 ImGuiWindowFlags_NoResize |
                 ImGuiWindowFlags_NoMove |
                 ImGuiWindowFlags_NoCollapse);
    
    // Header with minimize button
    ImGui::Text("🤖 AI Assistant");
    ImGui::SameLine(m_Size.x - 60);
    if (ImGui::Button("−##Minimize")) {
        m_IsExpanded = false;
    }
    
    // Body
    RenderBody();
    
    // Footer
    RenderFooter();
    
    ImGui::End();
}

void AssistantPanel::RenderMinimized() {
    // Floating button when minimized
    ImGui::SetNextWindowPos(ImVec2(10, ImGui::GetIO().DisplaySize.y - 50));
    ImGui::Begin("AI Assistant Minimized", nullptr,
                 ImGuiWindowFlags_NoTitleBar |
                 ImGuiWindowFlags_NoResize |
                 ImGuiWindowFlags_NoMove |
                 ImGuiWindowFlags_NoBackground);
    
    // Pulse animation if there are new suggestions
    if (m_NewSuggestionPulse > 0.0f) {
        ImGui::PushStyleColor(ImGuiCol_Button, 
                              ImVec4(0.2f, 0.8f, 0.2f, 1.0f));
    }
    
    if (ImGui::Button("🤖##Expand", ImVec2(40, 40))) {
        m_IsExpanded = true;
        m_ExpandAnim = 0.0f;
    }
    
    if (m_NewSuggestionPulse > 0.0f) {
        ImGui::PopStyleColor();
        m_NewSuggestionPulse -= ImGui::GetIO().DeltaTime;
    }
    
    ImGui::End();
}

void AssistantPanel::RenderHeader() {
    ImGui::Text("AI Assistant");
}

void AssistantPanel::RenderBody() {
    // Main content from AssistantInterface without nested ImGui::Begin
    m_Interface.RenderContent();
}

void AssistantPanel::RenderFooter() {
    ImGui::Separator();
    
    auto state = m_Interface.GetState();
    ImGui::Text("Patterns: %d | Confidence: ", state.patterns_learned);
    ImGui::SameLine();
    if (state.confidence) ImGui::Text("%.0f%%", *state.confidence * 100);
    else ImGui::TextUnformatted("Unavailable");
}

void AssistantPanel::SetPosition(ImVec2 position) {
    m_Position = position;
}

void AssistantPanel::SetSize(ImVec2 size) {
    m_Size = size;
}

void AssistantPanel::SetOnSuggestionCallback(
    std::function<void(const std::string&)> callback) {
    m_OnSuggestionCallback = callback;
    m_Interface.SetOnSuggestionAccepted(callback);
}

} // namespace SZM::AI::UI
