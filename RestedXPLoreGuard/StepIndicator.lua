-- SPDX-License-Identifier: GPL-3.0-or-later
local _, NS = ...
local indicators = {}
NS.stepIndicators = indicators

local function hasNewQuest(step)
    if not step or not step.active or step.hidewindow or step.hidetip then return false end
    for _, element in ipairs(step.elements or {}) do
        -- Ignore invisible guide conditions and already completed/skipped tasks.
        local text = element.text or element.rawtext or element.tooltipText
        if type(text) == "string" and text:find("%S")
            and not element.completed and not element.skip
            and NS.Classify(element.questId) == "forever" then
            return true
        end
    end
    return false
end

local function hideTooltip(badge)
    if GameTooltip and GameTooltip:IsOwned(badge) then GameTooltip:Hide() end
end

local function createIndicator(frame, modern)
    -- Plain child frame: follows dragging, scaling and hiding without adding
    -- secure/protected actions to RestedXP's ordinary layout frames.
    local badge = CreateFrame("Frame", nil, frame)
    badge:SetSize(32, 32)
    if modern then
        -- Keep V2 inside the item so its scroll container cannot clip the logo.
        badge:SetPoint("TOPRIGHT", frame, "TOPRIGHT", -3, 4)
    else
        badge:SetPoint("TOPLEFT", frame, "TOPRIGHT", 3, 7)
    end
    badge:EnableMouse(true)
    local icon = badge:CreateTexture(nil, "ARTWORK")
    icon:SetAllPoints()
    badge.icon = icon
    local fallback = badge:CreateFontString(nil, "OVERLAY", "GameFontNormalLarge")
    fallback:SetPoint("CENTER")
    fallback:SetText("F")
    fallback:SetTextColor(0.35, 1, 0.8)
    badge.fallback = fallback
    if C_Texture and C_Texture.GetAtlasInfo and C_Texture.GetAtlasInfo("logo-wow-forever") then
        icon:SetAtlas("logo-wow-forever", false)
        fallback:Hide()
    else
        icon:Hide()
        fallback:Show()
    end
    badge:SetScript("OnEnter", function(self)
        if not GameTooltip then return end
        GameTooltip:SetOwner(self, "ANCHOR_RIGHT")
        GameTooltip:SetText("New Forever Quest", 0.35, 1, 0.8)
        GameTooltip:AddLine("This step includes a new Forever quest.", 1, 1, 1, true)
        GameTooltip:AddLine("Read the quest text and confirm manually.", 1, 1, 1, true)
        GameTooltip:Show()
    end)
    badge:SetScript("OnLeave", hideTooltip)
    badge:SetScript("OnHide", hideTooltip)
    indicators[frame] = badge
    return badge
end

function NS.UpdateStepIndicators()
    local wanted = {}
    local rxp = NS.Enabled() and NS.GetRestedXP()
    if rxp and not rxp.isHidden and rxp.RXPFrame then
        local active, byIndex = {}, {}
        for _, step in ipairs(rxp.RXPFrame.activeSteps or {}) do
            active[step] = true
            if step.index then byIndex[step.index] = step end
        end
        local function visit(frame, step, modern)
            if not frame or not active[step] or not hasNewQuest(step) then return end
            if frame.IsForbidden and frame:IsForbidden() then return end
            if not frame:IsVisible() then return end
            wanted[frame] = true
            local badge = indicators[frame] or createIndicator(frame, modern)
            badge:SetFrameLevel(frame:GetFrameLevel() + 5)
            badge:Show()
        end
        local current = rxp.RXPFrame.CurrentStepFrame
        for _, frame in ipairs(current and current.framePool or {}) do
            visit(frame, frame.step, false)
        end
        -- V2 AceGUI widgets expose their underlying frame and rendered index.
        -- Only inspect the local player's items, never remote party steps.
        local v2 = rxp.v2
        local players = v2 and v2.state and v2.state.player
        local player = rxp.player and rxp.player.name
        local state = player and players and players[player]
        for _, item in ipairs(state and state.activeStepItems or {}) do
            visit(item.frame, byIndex[item.rxpRenderIndex], true)
        end
    end
    for frame, badge in pairs(indicators) do
        if not wanted[frame] then
            hideTooltip(badge)
            badge:Hide()
        end
    end
end

-- RXP recycles step frames and changes completion/visibility without necessarily
-- emitting a game event. A lightweight 5 Hz refresh covers both V1 and V2.
local updater = CreateFrame("Frame")
local elapsed = 0
updater:SetScript("OnUpdate", function(_, delta)
    elapsed = elapsed + delta
    if elapsed < 0.2 then return end
    elapsed = 0
    NS.UpdateStepIndicators()
end)
