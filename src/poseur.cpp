// Place les objets dans Gazebo en parlant directement à gz-transport (sans ros_gz_bridge).
#include <gz/msgs/boolean.pb.h>
#include <gz/msgs/pose_v.pb.h>
#include <gz/transport/Node.hh>
#include <atomic>
#include <chrono>
#include <cmath>
#include <functional>
#include <memory>
#include <sstream>
#include <string>
#include <rclcpp/rclcpp.hpp>
#include <std_msgs/msg/string.hpp>

class Poseur : public rclcpp::Node {
 public:
  Poseur() : Node("poseur_gazebo") {
    sub_ = create_subscription<std_msgs::msg::String>(
      "/sim/poses", 1, [this](const std_msgs::msg::String & m) { placer(m.data); });
  }

 private:
  void placer(const std::string & texte) {
    const auto t = std::chrono::steady_clock::now();
    if (attente_ && t - envoi_ < std::chrono::seconds(1)) return;
    gz::msgs::Pose_V req;
    std::istringstream flux(texte);
    std::string nom;
    double x, y, z, lacet;
    while (flux >> nom >> x >> y >> z >> lacet) {
      auto * p = req.add_pose();
      p->set_name(nom);
      p->mutable_position()->set_x(x);
      p->mutable_position()->set_y(y);
      p->mutable_position()->set_z(z);
      p->mutable_orientation()->set_z(std::sin(lacet / 2));
      p->mutable_orientation()->set_w(std::cos(lacet / 2));
    }
    attente_ = true;
    envoi_ = t;
    std::function<void(const gz::msgs::Boolean &, const bool)> retour =
      [this](const gz::msgs::Boolean & rep, const bool ok) {
        attente_ = false;
        if (ok && rep.data() && !annonce_.exchange(true)) {
          RCLCPP_INFO(get_logger(), "OK : voitures, ambulances et pietons places dans Gazebo");
        }
      };
    gz_.Request("/world/carrefour/set_pose_vector", req, retour);
    if (!annonce_ && t - debut_ > std::chrono::seconds(15)) {
      RCLCPP_WARN_THROTTLE(get_logger(), *get_clock(), 5000, "Gazebo ne repond pas encore");
    }
  }

  rclcpp::Subscription<std_msgs::msg::String>::SharedPtr sub_;
  std::atomic<bool> attente_{false}, annonce_{false};
  std::chrono::steady_clock::time_point envoi_{}, debut_{std::chrono::steady_clock::now()};
  gz::transport::Node gz_;
};

int main(int argc, char ** argv) {
  rclcpp::init(argc, argv);
  rclcpp::spin(std::make_shared<Poseur>());
  rclcpp::shutdown();
  return 0;
}
