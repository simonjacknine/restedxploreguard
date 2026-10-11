-- SPDX-License-Identifier: GPL-3.0-or-later
local addonName, NS = ...
local events = CreateFrame("Frame")
local notice = CreateFrame("Frame", "RestedXPLoreGuardNotice", QuestFrame or UIParent)
notice:SetSize(48, 48)
notice:SetFrameStrata("DIALOG")
notice:EnableMouse(false)
local icon = notice:CreateTexture(nil, "ARTWORK")
icon:SetAllPoints()
notice.icon = icon
local hasLogo = C_Texture and C_Texture.GetAtlasInfo and C_Texture.GetAtlasInfo("logo-wow-forever")
if hasLogo then icon:SetAtlas("logo-wow-forever", false) end
notice:Hide()
local announcedID

local function printMessage(message)
    if DEFAULT_CHAT_FRAME then
        DEFAULT_CHAT_FRAME:AddMessage("|cff59ffccRestedXP LoreGuard:|r " .. message)
    end
end

local function initialize()
    if type(RestedXPLoreGuardDB) ~= "table" then RestedXPLoreGuardDB = {} end
    NS.db = RestedXPLoreGuardDB
    if type(NS.db.overrides) ~= "table" then NS.db.overrides = {} end
    if type(NS.db.enabled) ~= "boolean" then NS.db.enabled = true end
end

local function refreshNotice()
    local id = GetQuestID and GetQuestID()
    if not NS.Enabled() or NS.Classify(id) ~= "forever" then notice:Hide(); return end
    if announcedID ~= id then
        printMessage("New Forever Quest")
        announcedID = id
    end
    if hasLogo and QuestFrame and QuestFrame:IsShown() then
        notice:SetPoint("TOP", QuestFrame, "BOTTOM", 0, 2)
        notice:Show()
    else
        notice:Hide() -- Chat notification also works with replacement quest UIs.
    end
end

local function status()
    NS.Install()
    printMessage((NS.Enabled() and "Enabled. " or "Disabled. ") .. (NS.status or "Not connected"))
end

local function refreshOpenQuest()
    local event = NS.VisibleEvent()
    if event == "QUEST_DETAIL" or event == "QUEST_PROGRESS" or event == "QUEST_COMPLETE" then
        refreshNotice()
    else
        notice:Hide()
    end
end

SLASH_RESTEDXPLOREGUARD1 = "/rxplg"
SLASH_RESTEDXPLOREGUARD2 = "/loreguard"
SlashCmdList.RESTEDXPLOREGUARD = function(input)
    initialize()
    local command, value = (input or ""):lower():match("^%s*(%S*)%s*(.-)%s*$")
    if command == "on" or command == "off" then
        NS.db.enabled = command == "on"
        if not NS.db.enabled then notice:Hide() end
        status()
        refreshOpenQuest()
    elseif command == "allow" or command == "protect" or command == "reset" then
        local id = tonumber(value)
        if not NS.ValidID(id) then printMessage("Please enter a valid quest ID."); return end
        if command == "reset" then NS.db.overrides[id] = nil
        else NS.db.overrides[id] = command end
        printMessage("Quest " .. id .. ": " .. NS.Classify(id))
        refreshOpenQuest()
    elseif command == "id" then
        local id = GetQuestID and GetQuestID()
        printMessage("Quest " .. tostring(id or "?") .. ": " .. NS.Classify(id))
    elseif command == "" or command == "status" then
        status()
    else
        printMessage("/rxplg on | off | status | id | allow ID | protect ID | reset ID")
    end
end

events:SetScript("OnEvent", function(_, event, arg1)
    if event == "ADDON_LOADED" then
        if arg1 == addonName then initialize() end
    elseif event == "PLAYER_LOGIN" or event == "PLAYER_ENTERING_WORLD" or event == "PLAYER_REGEN_ENABLED" then
        initialize()
        NS.Install()
        if event == "PLAYER_LOGIN" then
            if QuestFrame then QuestFrame:HookScript("OnHide", function() notice:Hide() end) end
        elseif event == "PLAYER_ENTERING_WORLD" and NS.Enabled() and not NS.integrated then
            printMessage(NS.status .. ". Use /rxplg status to check the integration again.")
        end
    elseif event == "QUEST_FINISHED" or event == "GOSSIP_SHOW" or event == "GOSSIP_CLOSED" then
        notice:Hide()
        announcedID = nil
    else
        refreshNotice()
    end
end)
for _, event in ipairs({"ADDON_LOADED", "PLAYER_LOGIN", "PLAYER_ENTERING_WORLD", "PLAYER_REGEN_ENABLED",
    "QUEST_DETAIL", "QUEST_PROGRESS", "QUEST_COMPLETE", "QUEST_FINISHED", "GOSSIP_SHOW", "GOSSIP_CLOSED"}) do
    events:RegisterEvent(event)
end
