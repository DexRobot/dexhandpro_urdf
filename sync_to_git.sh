#!/bin/bash

# ==========================================
# Git 交互式同步脚本
# ==========================================
#
# 功能：
# 1. 本地同步到云端（上传）
# 2. 云端同步到本地（下载）
# 3. 双向同步
# 4. 交互式安全输入用户名和密码
# ==========================================

# 自动获取脚本所在目录作为工作目录
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WORK_DIR="$SCRIPT_DIR"

# 颜色输出
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
MAGENTA='\033[0;35m'
CYAN='\033[0;36m'
BOLD='\033[1m'
NC='\033[0m' # No Color

# 全局变量
GIT_USERNAME=""
GIT_PASSWORD=""
REMOTE_URL=""
REMOTE_URL_WITH_CRED=""
CURRENT_BRANCH=""

# 日志函数
log_info() {
    echo -e "${GREEN}[INFO]${NC} $1"
}

log_warn() {
    echo -e "${YELLOW}[WARN]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

log_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

# 显示标题
show_header() {
    clear
    echo -e "${CYAN}========================================${NC}"
    echo -e "${BOLD}${CYAN}    Git 同步管理工具${NC}"
    echo -e "${CYAN}========================================${NC}"
    echo ""
}

# 显示主菜单
show_menu() {
    echo -e "${BOLD}请选择操作：${NC}"
    echo ""
    echo -e "  ${GREEN}1)${NC} 本地同步到云端（上传本地更改）"
    echo -e "  ${BLUE}2)${NC} 云端同步到本地（下载云端更改）"
    echo -e "  ${CYAN}3)${NC} 双向同步（先下载后上传）"
    echo -e "  ${YELLOW}4)${NC} 查看当前状态"
    echo -e "  ${MAGENTA}5)${NC} 切换/查看分支"
    echo -e "  ${RED}0)${NC} 退出"
    echo ""
    echo -n -e "${BOLD}请输入选项 [0-5]: ${NC}"
}

# 初始化环境
init_environment() {
    # 切换到工作目录
    cd "$WORK_DIR" || {
        log_error "无法切换到目录: $WORK_DIR"
        exit 1
    }

    log_info "当前工作目录: $(pwd)"

    # 检查是否是 git 仓库
    if [ ! -d ".git" ]; then
        log_error "当前目录不是 git 仓库"
        exit 1
    fi

    # 获取远程仓库 URL
    REMOTE_URL=$(git remote get-url origin 2>/dev/null)

    if [ -z "$REMOTE_URL" ]; then
        log_error "未找到远程仓库 origin"
        exit 1
    fi

    # 获取当前分支
    CURRENT_BRANCH=$(git branch --show-current)

    log_info "远程仓库: $REMOTE_URL"
    log_info "当前分支: $CURRENT_BRANCH"
    echo ""
}

# 输入凭据
input_credentials() {
    # 检查是否是 SSH URL
    if [[ "$REMOTE_URL" == git@* ]] || [[ "$REMOTE_URL" == ssh://* ]]; then
        log_info "检测到 SSH 协议，将使用 SSH 密钥认证"
        REMOTE_URL_WITH_CRED="$REMOTE_URL"
        return 0
    fi

    # 检查是否已经输入过凭据
    if [ -n "$GIT_USERNAME" ] && [ -n "$GIT_PASSWORD" ]; then
        echo -n -e "${YELLOW}是否使用已保存的凭据？(Y/n): ${NC}"
        read -r use_saved
        if [[ "$use_saved" =~ ^[Nn]$ ]]; then
            GIT_USERNAME=""
            GIT_PASSWORD=""
        else
            return 0
        fi
    fi

    # 输入用户名
    echo -n -e "${BOLD}请输入 Git 用户名: ${NC}"
    read -r GIT_USERNAME

    if [ -z "$GIT_USERNAME" ]; then
        log_error "用户名不能为空"
        return 1
    fi

    # 输入密码（隐藏输入）
    echo -n -e "${BOLD}请输入 Git 密码/Token: ${NC}"
    read -s GIT_PASSWORD
    echo ""

    if [ -z "$GIT_PASSWORD" ]; then
        log_error "密码不能为空"
        return 1
    fi

    # 构建带凭据的 URL
    if [[ "$REMOTE_URL" == https://* ]] || [[ "$REMOTE_URL" == http://* ]]; then
        REMOTE_URL_WITH_CRED=$(echo "$REMOTE_URL" | sed "s|https://|https://${GIT_USERNAME}:${GIT_PASSWORD}@|" | sed "s|http://|http://${GIT_USERNAME}:${GIT_PASSWORD}@|")
    else
        log_warn "远程仓库不是 HTTP/HTTPS 协议，将尝试使用默认方式"
        REMOTE_URL_WITH_CRED="$REMOTE_URL"
    fi

    log_success "凭据已设置"
    echo ""
    return 0
}

# 查看当前状态
show_status() {
    log_info "正在检查工作区状态..."
    echo ""
    git status
    echo ""

    log_info "最近的提交："
    git log --oneline -5
    echo ""
}

# 设置远程仓库地址
manage_remote() {
    log_info "========== 远程仓库管理 =========="
    echo ""

    # 显示当前远程仓库
    log_info "当前远程仓库："
    git remote -v
    echo ""

    echo -e "${BOLD}请选择操作：${NC}"
    echo "  1) 查看远程仓库"
    echo "  2) 添加远程仓库"
    echo "  3) 修改远程仓库地址"
    echo "  4) 删除远程仓库"
    echo "  0) 返回主菜单"
    echo ""
    echo -n "请选择 [0-4]: "
    read -r remote_choice

    case $remote_choice in
        1)
            log_info "所有远程仓库："
            git remote -v
            ;;
        2)
            echo -n "请输入远程仓库名称 (如 origin): "
            read -r remote_name
            echo -n "请输入远程仓库地址: "
            read -r remote_url

            if [ -n "$remote_name" ] && [ -n "$remote_url" ]; then
                git remote add "$remote_name" "$remote_url"
                if [ $? -eq 0 ]; then
                    log_success "✓ 远程仓库添加成功"
                    REMOTE_URL="$remote_url"
                else
                    log_error "✗ 添加失败"
                fi
            else
                log_error "名称和地址不能为空"
            fi
            ;;
        3)
            echo -n "请输入要修改的远程仓库名称 (默认 origin): "
            read -r remote_name
            remote_name=${remote_name:-origin}

            echo -n "请输入新的远程仓库地址: "
            read -r remote_url

            if [ -n "$remote_url" ]; then
                git remote set-url "$remote_name" "$remote_url"
                if [ $? -eq 0 ]; then
                    log_success "✓ 远程仓库地址修改成功"
                    REMOTE_URL="$remote_url"
                    # 清除已保存的凭据，因为新仓库可能需要不同的凭据
                    GIT_USERNAME=""
                    GIT_PASSWORD=""
                    log_info "凭据已清除，下次同步时需要重新输入"
                else
                    log_error "✗ 修改失败"
                fi
            else
                log_error "地址不能为空"
            fi
            ;;
        4)
            echo -n "请输入要删除的远程仓库名称: "
            read -r remote_name

            if [ -n "$remote_name" ]; then
                echo -n -e "${RED}确认删除远程仓库 '$remote_name'？(y/N): ${NC}"
                read -r confirm
                if [[ "$confirm" =~ ^[Yy]$ ]]; then
                    git remote remove "$remote_name"
                    if [ $? -eq 0 ]; then
                        log_success "✓ 远程仓库删除成功"
                    else
                        log_error "✗ 删除失败"
                    fi
                else
                    log_info "已取消"
                fi
            fi
            ;;
        0)
            return
            ;;
        *)
            log_error "无效选项"
            ;;
    esac
    echo ""
}

# 分支管理
manage_branch() {
    log_info "========== 分支管理 =========="
    echo ""

    # 显示当前分支
    log_info "当前分支: $CURRENT_BRANCH"
    echo ""

    # 显示所有分支
    log_info "本地分支："
    git branch
    echo ""

    log_info "远程分支："
    git branch -r 2>/dev/null || log_warn "无远程分支或未连接远程仓库"
    echo ""

    echo -e "${BOLD}请选择操作：${NC}"
    echo "  1) 查看所有分支"
    echo "  2) 创建新分支"
    echo "  3) 切换分支"
    echo "  4) 删除分支"
    echo "  5) 拉取远程分支"
    echo "  0) 返回主菜单"
    echo ""
    echo -n "请选择 [0-5]: "
    read -r branch_choice

    case $branch_choice in
        1)
            log_info "本地分支："
            git branch -v
            echo ""
            log_info "远程分支："
            git branch -r
            ;;
        2)
            echo -n "请输入新分支名称: "
            read -r branch_name

            if [ -n "$branch_name" ]; then
                git branch "$branch_name"
                if [ $? -eq 0 ]; then
                    log_success "✓ 分支创建成功"
                    echo -n -e "${YELLOW}是否切换到新分支？(y/N): ${NC}"
                    read -r switch_branch
                    if [[ "$switch_branch" =~ ^[Yy]$ ]]; then
                        git checkout "$branch_name"
                        CURRENT_BRANCH="$branch_name"
                        log_success "✓ 已切换到分支: $branch_name"
                    fi
                else
                    log_error "✗ 创建失败"
                fi
            fi
            ;;
        3)
            echo -n "请输入要切换的分支名称: "
            read -r branch_name

            if [ -n "$branch_name" ]; then
                git checkout "$branch_name"
                if [ $? -eq 0 ]; then
                    CURRENT_BRANCH="$branch_name"
                    log_success "✓ 已切换到分支: $branch_name"
                else
                    log_error "✗ 切换失败"
                fi
            fi
            ;;
        4)
            echo -n "请输入要删除的分支名称: "
            read -r branch_name

            if [ -n "$branch_name" ]; then
                if [ "$branch_name" = "$CURRENT_BRANCH" ]; then
                    log_error "不能删除当前所在分支"
                else
                    echo -n -e "${RED}确认删除分支 '$branch_name'？(y/N): ${NC}"
                    read -r confirm
                    if [[ "$confirm" =~ ^[Yy]$ ]]; then
                        git branch -d "$branch_name"
                        if [ $? -ne 0 ]; then
                            echo -n -e "${YELLOW}分支未完全合并，是否强制删除？(y/N): ${NC}"
                            read -r force_delete
                            if [[ "$force_delete" =~ ^[Yy]$ ]]; then
                                git branch -D "$branch_name"
                                [ $? -eq 0 ] && log_success "✓ 分支已强制删除"
                            fi
                        else
                            log_success "✓ 分支删除成功"
                        fi
                    fi
                fi
            fi
            ;;
        5)
            # 输入凭据
            if ! input_credentials; then
                return 1
            fi

            log_info "正在拉取远程分支列表..."

            # 使用 GIT_TERMINAL_PROMPT=0 避免交互式提示
            GIT_TERMINAL_PROMPT=0 GIT_ASKPASS=echo git fetch "$REMOTE_URL_WITH_CRED" 2>&1

            if [ $? -eq 0 ]; then
                log_success "✓ 远程分支列表已更新"
                git branch -r
            else
                log_error "✗ 拉取失败"
            fi
            ;;
        0)
            return
            ;;
        *)
            log_error "无效选项"
            ;;
    esac
    echo ""
}

# ==========================================
# 同步用的公共步骤
# ==========================================

# 确认远程仓库地址，允许就地修改；地址变更后清除已保存的凭据
confirm_remote_url() {
    log_info "当前远程仓库地址："
    echo "  $REMOTE_URL"
    echo ""
    echo -n -e "${YELLOW}是否需要修改远程仓库地址？(y/N): ${NC}"
    read -r modify_remote

    if [[ "$modify_remote" =~ ^[Yy]$ ]]; then
        echo -n "请输入新的远程仓库地址: "
        read -r new_remote_url

        if [ -n "$new_remote_url" ]; then
            if git remote set-url origin "$new_remote_url"; then
                REMOTE_URL="$new_remote_url"
                log_success "✓ 远程仓库地址已更新为: $REMOTE_URL"
                # 新仓库可能需要不同的凭据
                GIT_USERNAME=""
                GIT_PASSWORD=""
            else
                log_error "✗ 修改失败，使用原地址"
            fi
        else
            log_warn "地址为空，使用原地址"
        fi
        echo ""
    fi
}

# 有未提交的更改时，询问是否先暂存
stash_local_changes() {
    if git diff --quiet && git diff --cached --quiet; then
        return 0
    fi

    log_warn "检测到本地有未提交的更改"
    echo -n -e "${YELLOW}是否暂存这些更改？(y/N): ${NC}"
    read -r stash_changes

    if [[ "$stash_changes" =~ ^[Yy]$ ]]; then
        log_info "暂存本地更改..."
        git stash push -m "自动暂存: $(date '+%Y-%m-%d %H:%M:%S')"
    else
        log_warn "将尝试合并，可能会出现冲突"
    fi
}

# 拉取完成后，询问是否恢复自动暂存的更改
restore_stash() {
    if ! git stash list | grep -q "自动暂存"; then
        return 0
    fi

    echo -n -e "${YELLOW}是否恢复暂存的更改？(y/N): ${NC}"
    read -r pop_stash

    if [[ "$pop_stash" =~ ^[Yy]$ ]]; then
        log_info "恢复暂存的更改..."
        git stash pop
    fi
}

# 拉取云端更改：先保护本地未提交的改动，拉取后再恢复
pull_from_remote() {
    stash_local_changes

    log_info "从远程拉取最新更改..."

    # 使用 GIT_TERMINAL_PROMPT=0 避免交互式提示
    GIT_TERMINAL_PROMPT=0 GIT_ASKPASS=echo git pull "$REMOTE_URL_WITH_CRED" "$CURRENT_BRANCH" 2>&1

    if [ $? -ne 0 ]; then
        log_error "✗ 拉取失败，可能存在冲突"
        return 1
    fi

    log_success "✓ 云端同步到本地成功！"
    restore_stash
    echo ""
}

# 暂存全部文件（含被 .gitignore 忽略的）、提交并推送
commit_and_push() {
    log_info "检查工作区状态..."
    git status --short
    echo ""

    # 显示被忽略的文件（如果有）
    if [ -f ".gitignore" ]; then
        local ignored_files=$(git status --ignored --short | grep '^!!')
        if [ -n "$ignored_files" ]; then
            log_info "检测到被 .gitignore 忽略的文件，将一并提交："
            echo "$ignored_files" | sed 's/^!! /  - /'
            echo ""
        fi
    fi

    # 默认添加所有文件，包括被忽略的文件
    log_info "添加所有文件（包括被 .gitignore 忽略的文件）..."

    # 方法1: 先添加所有已跟踪的文件
    git add -A

    # 方法2: 强制添加所有未跟踪的文件，包括被忽略的
    find . -type f \
        ! -path "./.git/*" \
        ! -path "./.git" \
        -exec git add -f {} + 2>/dev/null

    # 显示将要提交的文件
    echo ""
    log_info "将要提交的文件："
    git diff --cached --name-status | head -n 50

    # 如果文件太多，显示统计
    local file_count=$(git diff --cached --name-status | wc -l)
    if [ "$file_count" -gt 50 ]; then
        echo "  ... 还有 $((file_count - 50)) 个文件"
    fi
    echo ""
    log_info "共 $file_count 个文件将被提交"
    echo ""

    # 检查是否有更改需要提交
    if git diff --cached --quiet; then
        log_warn "没有需要提交的更改"
    else
        # 提交更改
        echo -n -e "${BOLD}请输入提交信息（留空使用默认）: ${NC}"
        read -r commit_msg

        if [ -z "$commit_msg" ]; then
            commit_msg="自动同步: $(date '+%Y-%m-%d %H:%M:%S')"
        fi

        log_info "提交更改: $commit_msg"
        git commit -m "$commit_msg"
    fi

    # 推送到远程
    log_info "推送到远程仓库..."

    # 使用 GIT_TERMINAL_PROMPT=0 避免交互式提示
    GIT_TERMINAL_PROMPT=0 GIT_ASKPASS=echo git push "$REMOTE_URL_WITH_CRED" "$CURRENT_BRANCH" 2>&1

    if [ $? -ne 0 ]; then
        log_error "✗ 推送失败，请检查用户名、密码或网络连接"
        return 1
    fi

    log_success "✓ 本地同步到云端成功！"
    echo ""
}

# ==========================================
# 三种同步方式（都复用上面的公共步骤）
# ==========================================

# 本地同步到云端
sync_local_to_remote() {
    log_info "========== 本地同步到云端 =========="
    echo ""

    confirm_remote_url

    # 输入凭据
    if ! input_credentials; then
        return 1
    fi

    commit_and_push
}

# 云端同步到本地
sync_remote_to_local() {
    log_info "========== 云端同步到本地 =========="
    echo ""

    confirm_remote_url

    # 输入凭据
    if ! input_credentials; then
        return 1
    fi

    pull_from_remote
}

# 双向同步：先拉取，再推送
sync_bidirectional() {
    log_info "========== 双向同步 =========="
    echo ""

    confirm_remote_url

    # 输入凭据（双向同步只需输入一次）
    if ! input_credentials; then
        return 1
    fi

    log_info "步骤 1/2: 从云端拉取最新更改..."
    echo ""
    pull_from_remote || return 1

    log_info "步骤 2/2: 将本地更改推送到云端..."
    echo ""
    commit_and_push || return 1

    log_success "✓ 双向同步完成！"
    echo ""
}

# 主程序
main() {
    show_header

    # 初始化环境
    init_environment

    # 主循环
    while true; do
        show_menu
        read -r choice

        case $choice in
            1)
                echo ""
                sync_local_to_remote
                ;;
            2)
                echo ""
                sync_remote_to_local
                ;;
            3)
                echo ""
                sync_bidirectional
                ;;
            4)
                echo ""
                show_status
                ;;
            5)
                echo ""
                manage_branch
                ;;
            0)
                echo ""
                log_info "退出程序"
                exit 0
                ;;
            *)
                echo ""
                log_error "无效的选项，请重新选择"
                echo ""
                ;;
        esac

        # 等待用户按键继续
        echo -n -e "${CYAN}按回车键继续...${NC}"
        read -r
        show_header
        init_environment
    done
}

# 运行主程序
main

# ==========================================
# 使用说明：
# ==========================================
#
# 运行方式：
# ./sync_to_git.sh
#
# 安全提示：
# 1. 密码使用隐藏输入，不会显示在屏幕上
# 2. 凭据只在内存中保存，脚本退出后自动清除
# 3. 建议使用 Personal Access Token 代替密码
# 4. 更安全的方式是使用 SSH 密钥认证
#
# ==========================================
